import requests
import pandas as pd
from multiprocessing import Process, Queue
import time
from datetime import datetime
from post_telegram import send_telegram_message
import os
from dotenv import load_dotenv

load_dotenv()


BINANCE_FUTURES_API_BASE = "https://fapi.binance.com/fapi/v1/klines"

def get_top_200_tokens(max_tokens_check):
    url = "https://fapi.binance.com/fapi/v1/ticker/24hr"
    resp = requests.get(url).json()

    # Filter for USDT pairs only
    usdt_pairs = [item for item in resp if item["symbol"].endswith("USDT")]

    top200 = sorted(usdt_pairs, key=lambda x: float(x["quoteVolume"]), reverse=True)[:max_tokens_check]

    symbols = [item["symbol"] for item in top200]

    symbols = list(dict.fromkeys(symbols))

    return symbols

def get_klines(symbol, interval, start_time=None, end_time=None, limit=500):
    """Fetches kline (candlestick) data from Binance Futures API."""
    params = {
        "symbol": symbol,
        "interval": interval,
        "limit": limit
    }
    if start_time:
        params["startTime"] = start_time
    if end_time:
        params["endTime"] = end_time

    response = requests.get(BINANCE_FUTURES_API_BASE, params=params)
    response.raise_for_status()
    print(response.json())
    return response.json()

def calculate_price_change(klines):
    """Calculates the percentage price change from the first to the last close price in a list of klines."""
    if not klines or len(klines) < 1:
        return 0.0
    first_open = float(klines[0][1])
    last_close = float(klines[0][4])
    if first_open == 0:
        return 0.0
    return ((last_close - first_open) / first_open) * 100


def get_liquidations(coin, range, resolution):

    url = f"https://velo.xyz/api/m/liquidations?coin={coin}&range={range}&resolution={resolution}"

    response = requests.get(url)

    if response.status_code == 200:
        return response.json()['d']

    else:
        print(response.status_code)


def get_latest_liquidations(data):
    if not data:
        return []
    
    total_liquidations = []
    for entry in data:
        timestamp = entry[0]
        short_value = entry[3]
        total_liquidations.append({"timestamp": timestamp, "short_value": short_value})

    total_liquidations.sort(key=lambda x: x['timestamp'], reverse=True)


    df = pd.DataFrame(total_liquidations)
    total_liquidation = df["short_value"].sum()

    #print(df)

    return total_liquidation, df['timestamp'].iloc[0]

def worker(interval, symbols, timestamp, queue, delay=0):

    if delay > 0:
        print(f"{interval}: waiting {delay:.1f} seconds before starting...")
        time.sleep(delay)
        
    tokens_price_changes = {}

    for symbol in symbols:
        try:    
            klines = get_klines(symbol, interval, start_time=timestamp*1000)
            if klines:
                price_change = calculate_price_change(klines)
                print(f"Price change for {symbol} in the last {interval} : {price_change}%")
                tokens_price_changes[symbol] = price_change
            else:
                    print(f"No data found for {symbol}")    
        except Exception as e:
            print(f"Error fetching data for {symbol}: {e}")
    df = pd.DataFrame.from_dict(tokens_price_changes, orient='index', columns=[interval])
    df = df.sort_values(by=interval, ascending=False)

    top_10 = df.head(10)
    bottom_10 = df.tail(10)

    df_new = pd.concat([top_10,bottom_10])
    df_new = df_new.reset_index()

    send_telegram_message(f"Liquidation spotted, loading top 10 str and weak tokens \n\n==================={interval}=================== \n\n {df_new}")

    print(f"==================={interval}===================")
    print(df_new)

    queue.put((interval, df_new))

def run_all_intervals(symbols, intervals, timestamp):
    queue = Queue()
    processes = []

    current_time = time.time()

    for interval in intervals:

        if interval == "5m":
            target_time = timestamp + 5*60
            delay = max(0, target_time - current_time)

        elif interval == "15m":
            target_time = timestamp + 15*60
            print(target_time)
            delay = max(0, target_time - current_time)

        elif interval == "30m":
            target_time = timestamp + 30*60
            delay = max(0, target_time - current_time)    

        elif interval == "1h":
            target_time = timestamp + 1*60*60
            delay = max(0, target_time - current_time)

        elif interval == "4h":
            target_time = timestamp + 4*60*60
            delay = max(0, target_time - current_time)                    

        p = Process(target=worker, args=(interval, symbols, timestamp, queue, delay))
        processes.append(p)
        p.start()

    results = {}
    for _ in intervals:
        interval, df = queue.get()
        results[interval] = df

    for p in processes:
        p.join()

    return results

if __name__ == "__main__":

    max_tokens_check = int(os.getenv("NO_OF_TOKENS"))
    min_liquidation = int(os.getenv("LIQUIDATE"))


    tokens = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOT", "LINK", "LTC", "HYPE"]
    all_data = []

    for token in tokens:
        data = get_liquidations(token, "86400000", "30%20minutes")
        all_data.extend(data)


    latest_liquidation, timestamp = get_latest_liquidations(all_data)
    print(latest_liquidation)
    print(timestamp)

    target_tokens = get_top_200_tokens(max_tokens_check)
    intervals = ["5m", "15m", "30m", "1h", "4h"]

    #tokens_price_changes = {}

    if float(latest_liquidation) > min_liquidation:
        interval_results = run_all_intervals(target_tokens, intervals, timestamp)

        for interval, df in interval_results.items():
            print(f"================= {interval} ==================")
            print(df)
    else:
        print("no mass liquidations")

