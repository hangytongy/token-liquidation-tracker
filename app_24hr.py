# app.py
import subprocess
import time

INTERVAL = 3 * 60  # 3 minutes in seconds

if __name__ == "__main__":
    while True:
        print("Running liquidate.py...")
        try:
            # Run the liquidate.py script
            subprocess.run(["python", "liquidate_24hr.py"], check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error running liquidate.py: {e}")
        
        print(f"Waiting {INTERVAL} seconds until next run...")
        time.sleep(INTERVAL)
