# Alternate upload-only entrypoint (no local save discovery, save_dir config, or .bak disk writes)
from main import main


if __name__ == "__main__":
    main(upload_only=True)
