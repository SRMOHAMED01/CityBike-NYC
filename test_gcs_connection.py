import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google.cloud import storage


if __name__ == "__main__":
    env_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).with_name(".env")
    load_dotenv(env_path)
    bucket = sys.argv[2] if len(sys.argv) > 2 else os.environ["GCS_BUCKET"]
    key_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    # Resolve relative credential paths beside the selected .env file.
    if key_path and not Path(key_path).is_absolute():
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(env_path.parent / key_path)

    client = storage.Client()
    # Verify object-listing permission without downloading any objects.
    first_object = next(iter(client.list_blobs(bucket, max_results=1, timeout=15, retry=None)), None)
    print(f"Connected to gs://{bucket}. Object listing succeeded.")
    print("At least one object is visible." if first_object else "No objects were returned.")
