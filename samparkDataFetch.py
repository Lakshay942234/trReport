import os
from dotenv import load_dotenv
import requests
import json
from typing import Optional, Any
import pandas as pd

# Load environment variables from .env file
load_dotenv()

class SamparkDataFetcher:
    def __init__(self, base_url: str = None, auth_token: str = None):
        """
        Initialize Sampark Data Fetcher with environment variables or direct parameters.
        
        Args:
            base_url: Base URL for Sampark API (optional, will use SAMPARK_BASE_URL from .env if not provided)
            auth_token: Authorization token for API access (optional, will use SAMPARK_AUTH_TOKEN from .env if not provided)
        """
        self.base_url = (base_url or os.getenv('SAMPARK_BASE_URL', '')).rstrip('/')
        self.auth_token = auth_token or os.getenv('SAMPARK_AUTH_TOKEN')
        
        if not self.base_url or not self.auth_token:
            raise ValueError(
                "Missing required configuration. Please provide base_url and auth_token "
                "or set SAMPARK_BASE_URL and SAMPARK_AUTH_TOKEN in your .env file"
            )
            
        self.session = requests.Session()
        self.headers = {
            'Authorization': self.auth_token,
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

    def fetch_training_data(self, start_date: str, end_date: str) -> Optional[Any]:
        """
        Fetch training data from Sampark API

        Args:
            start_date: Start date in format YYYY-MM-DD
            end_date: End date in format YYYY-MM-DD

        Returns:
            Parsed JSON data or None if request fails
        """
        print(f"\n{'='*60}")
        print(f"Fetching Sampark training data")
        print(f"Date range: {start_date} to {end_date}")
        print(f"{'='*60}")

        url = f"{self.base_url}/sync/training_data/start_date/{start_date}/end_date/{end_date}"

        try:
            response = self.session.get(
                url,
                headers=self.headers,
                timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                print(f"✓ Data fetched successfully")

                # Print summary based on data structure
                if isinstance(data, list):
                    print(f"   Records: {len(data)}")
                    if data and len(data) > 0:
                        print(f"   Sample keys: {list(data[0].keys())}")
                elif isinstance(data, dict):
                    print(f"   Keys: {list(data.keys())}")

                return data
            else:
                print(f"✗ Failed to fetch data: {response.status_code}")
                print(f"Response: {response.text[:500]}")
                return None

        except requests.exceptions.Timeout:
            print(f"✗ Request timeout after 30 seconds")
            return None
        except requests.exceptions.RequestException as e:
            print(f"✗ Request error: {str(e)}")
            return None
        except json.JSONDecodeError as e:
            print(f"✗ JSON decode error: {str(e)}")
            print(f"Response text: {response.text[:500]}")
            return None
        except Exception as e:
            print(f"✗ Unexpected error: {str(e)}")
            import traceback
            traceback.print_exc()
            return None

    def save_to_json(self, data: Any, filename: str):
        """Save data to JSON file in samparkData folder"""
        try:
            # Create samparkData directory if it doesn't exist
            os.makedirs('samparkData', exist_ok=True)

            # Ensure filename has .json extension and is in samparkData folder
            if not filename.endswith('.json'):
                filename += '.json'
            if not filename.startswith('samparkData/'):
                filename = os.path.join('samparkData', filename)

            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"✓ Data saved to {filename}")
        except Exception as e:
            print(f"✗ Error saving JSON file: {str(e)}")

    def save_to_csv(self, data: Any, filename: str):
        """Save data to CSV file in samparkData folder"""
        try:
            # Create samparkData directory if it doesn't exist
            os.makedirs('samparkData', exist_ok=True)

            # Ensure filename has .csv extension and is in samparkData folder
            if not filename.endswith('.csv'):
                filename += '.csv'
            if not filename.startswith('samparkData/'):
                filename = os.path.join('samparkData', filename)

            # Handle different data structures
            if isinstance(data, list):
                if not data or len(data) == 0:
                    print("⚠ No data to save to CSV")
                    return
                df = pd.DataFrame(data)
            elif isinstance(data, dict):
                # If data is a dict, try to convert it to DataFrame
                # This handles cases where the API returns nested structures
                try:
                    df = pd.DataFrame([data])
                except:
                    # If that fails, try to extract a list from the dict
                    for key, value in data.items():
                        if isinstance(value, list) and len(value) > 0:
                            df = pd.DataFrame(value)
                            print(f"ℹ Using '{key}' field for CSV export")
                            break
                    else:
                        print("⚠ Cannot convert dict to CSV format")
                        return
            else:
                print("⚠ Unsupported data type for CSV export")
                return

            df.to_csv(filename, index=False, encoding='utf-8')
            print(f"✓ Data saved to {filename}")
            print(f"   Rows: {len(df)}, Columns: {len(df.columns)}")
        except Exception as e:
            print(f"✗ Error saving CSV file: {str(e)}")
            import traceback
            traceback.print_exc()


# Main execution
if __name__ == "__main__":
    try:
        # Date range (last 10 days by default)
        from datetime import datetime, timedelta
        
        # Set default date range to last 10 days
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=9)).strftime("%Y-%m-%d")
        
        # Get date range from environment variables or use defaults
        START_DATE = os.getenv('SAMPARK_START_DATE', start_date)
        END_DATE = os.getenv('SAMPARK_END_DATE', end_date)

        print("\n" + "="*60)
        print("SAMPARK DATA FETCHER")
        print("="*60)
        print(f"Date Range: {START_DATE} to {END_DATE}")

        # Initialize fetcher with environment variables
        fetcher = SamparkDataFetcher()

        # Create samparkData directory if it doesn't exist
        os.makedirs("samparkData", exist_ok=True)

        # Fetch training data
        training_data = fetcher.fetch_training_data(START_DATE, END_DATE)

        if training_data is not None:
            # Save data
            base_filename = f"samparkData/sampark_training_{START_DATE}_to_{END_DATE}"

            print(f"\n{'='*60}")
            print("Saving data...")
            print(f"{'='*60}")

            # Save files in the samparkData directory
            fetcher.save_to_json(training_data, base_filename)
            fetcher.save_to_csv(training_data, base_filename)

            print(f"\n{'='*60}")
            print("✅ COMPLETE")
            print("="*60)
            print("\nFiles generated:")
            print(f"  • {base_filename}.json")
            print(f"  • {base_filename}.csv")
        else:
            print("\n❌ Failed to fetch data")

    except ValueError as e:
        print(f"\n❌ Configuration Error: {str(e)}")
        print("\nPlease make sure you have a valid .env file with the following variables:")
        print("  - SAMPARK_BASE_URL")
        print("  - SAMPARK_AUTH_TOKEN")
        print("\nOptional variables:")
        print(f"  - SAMPARK_START_DATE (default: {start_date})")
        print(f"  - SAMPARK_END_DATE (default: {end_date})")
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {str(e)}")
        import traceback
        traceback.print_exc()
 