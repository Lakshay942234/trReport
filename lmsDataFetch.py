import os
from dotenv import load_dotenv
import requests
import json
from typing import Optional, Dict, Any
import pandas as pd

# Load environment variables from .env file
load_dotenv()

class SupersetDataFetcher:
    def __init__(self):
        self.base_url = os.getenv('SUPERSET_BASE_URL', '').rstrip('/')
        self.username = os.getenv('SUPERSET_USERNAME')
        self.password = os.getenv('SUPERSET_PASSWORD')
        
        if not all([self.base_url, self.username, self.password]):
            raise ValueError("Missing required environment variables for Superset. Please check your .env file.")
            
        self.session = requests.Session()
        self.access_token = None
        self.csrf_token = None
        self.headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Referer': self.base_url
        }
    
    def login(self) -> bool:
        """Authenticate with Superset - matches requestToken in NestJS"""
        login_url = f"{self.base_url}/api/v1/security/login"
        
        payload = {
            "username": self.username,
            "password": self.password,
            "provider": "db",
            "refresh": False  # Changed to False to match NestJS
        }
        
        try:
            response = self.session.post(
                login_url,
                json=payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                self.access_token = data.get('access_token')
                if self.access_token:
                    self.headers['Authorization'] = f"Bearer {self.access_token}"
                
                # Get CSRF token after login
                try:
                    csrf_response = self.session.get(
                        f"{self.base_url}/api/v1/security/csrf_token/",
                        headers=self.headers,
                        timeout=30
                    )
                    if csrf_response.status_code == 200:
                        csrf_data = csrf_response.json()
                        self.csrf_token = csrf_data.get('result')
                        self.headers['X-CSRFToken'] = self.csrf_token
                        print("✓ CSRF token obtained")
                except Exception as e:
                    print(f"⚠ CSRF token warning: {str(e)}")
                
                print("✓ Login successful")
                return True
            else:
                print(f"✗ Login failed: {response.status_code}")
                print(f"Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"✗ Login error: {str(e)}")
            return False
    
    def fetch_chart_detail(self, chart_id: int, start_time: str = None, end_time: str = None) -> Optional[list]:
        """
        Fetch chart data - matches fetchChartDetail in NestJS
        This is the key method that replicates the backend logic
        """
        print(f"\n{'='*60}")
        print(f"Fetching chart {chart_id}")
        print(f"{'='*60}")
        
        try:
            # Step 1: Get chart metadata
            chart_url = f"{self.base_url}/api/v1/chart/{chart_id}"
            resp = self.session.get(chart_url, headers=self.headers, timeout=30)
            
            if resp.status_code != 200:
                print(f"✗ Failed to get chart metadata: {resp.status_code}")
                print(f"Response: {resp.text[:300]}")
                return None
            
            chart_data = resp.json()
            result = chart_data.get('result', {})
            
            print(f"✓ Chart metadata retrieved")
            print(f"   Chart name: {result.get('slice_name')}")
            print(f"   Viz type: {result.get('viz_type')}")
            
            # Step 2: Parse query_context (the chart's query configuration)
            query_context_str = result.get('query_context')
            params_str = result.get('params')
            
            if not query_context_str:
                print("✗ No query_context found in chart")
                return None
            
            chart_db_details = json.loads(query_context_str)
            chart_params_details = json.loads(params_str) if params_str else {}
            
            # Step 3: Modify query if time filters are provided
            if start_time and end_time:
                time_filtered_column = chart_params_details.get('granularity_sqla')
                if time_filtered_column and 'queries' in chart_db_details and len(chart_db_details['queries']) > 0:
                    # Remove row limit
                    if 'row_limit' in chart_db_details['queries'][0]:
                        del chart_db_details['queries'][0]['row_limit']
                    
                    # Add time filter
                    where_clause = f'("{time_filtered_column}"::VARCHAR >= \'{start_time}\' and "{time_filtered_column}"::VARCHAR <= \'{end_time}\')'
                    
                    if 'extras' not in chart_db_details['queries'][0]:
                        chart_db_details['queries'][0]['extras'] = {}
                    
                    chart_db_details['queries'][0]['extras']['where'] = where_clause
                    print(f"✓ Applied time filter: {start_time} to {end_time}")
            else:
                # Remove row limit to get all data
                if 'queries' in chart_db_details and len(chart_db_details['queries']) > 0:
                    if 'row_limit' in chart_db_details['queries'][0]:
                        del chart_db_details['queries'][0]['row_limit']
            
            # Step 4: Fetch the actual data
            data_url = f"{self.base_url}/api/v1/chart/data"
            
            print(f"\n📊 Executing query...")
            chart_resp = self.session.post(
                data_url,
                json=chart_db_details,
                headers=self.headers,
                timeout=60
            )
            
            if chart_resp.status_code == 200:
                response_data = chart_resp.json()
                
                if 'result' in response_data and len(response_data['result']) > 0:
                    data = response_data['result'][0].get('data', [])
                    print(f"✓ Data fetched successfully")
                    print(f"   Rows: {len(data)}")
                    
                    if data and len(data) > 0:
                        print(f"   Columns: {list(data[0].keys())}")
                    
                    return data
                else:
                    print("✗ No data in response")
                    return []
            else:
                print(f"✗ Failed to fetch chart data: {chart_resp.status_code}")
                print(f"Response: {chart_resp.text[:500]}")
                return None
                
        except Exception as e:
            print(f"✗ Error fetching chart detail: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
    
    def save_to_json(self, data: Any, filename: str):
        """Save data to JSON file in lmsData folder"""
        try:
            # Create lmsData directory if it doesn't exist
            os.makedirs('lmsData', exist_ok=True)
            
            # Ensure filename has .json extension and is in lmsData folder
            if not filename.endswith('.json'):
                filename += '.json'
            if not filename.startswith('lmsData/'):
                filename = os.path.join('lmsData', filename)
                
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"✓ Data saved to {filename}")
        except Exception as e:
            print(f"✗ Error saving JSON file: {str(e)}")
    
    def save_to_csv(self, data: list, filename: str):
        """Save data to CSV file in lmsData folder"""
        try:
            if not data or len(data) == 0:
                print("⚠ No data to save to CSV")
                return
            
            # Create lmsData directory if it doesn't exist
            os.makedirs('lmsData', exist_ok=True)
            
            # Ensure filename has .csv extension and is in lmsData folder
            if not filename.endswith('.csv'):
                filename += '.csv'
            if not filename.startswith('lmsData/'):
                filename = os.path.join('lmsData', filename)
            
            df = pd.DataFrame(data)
            df.to_csv(filename, index=False, encoding='utf-8')
            print(f"✓ Data saved to {filename}")
        except Exception as e:
            print(f"✗ Error saving CSV file: {str(e)}")
    
    def get_dashboard_details(self, dashboard_id: int) -> Optional[Dict]:
        """Get dashboard metadata"""
        print(f"\n{'='*60}")
        print(f"Fetching dashboard {dashboard_id}")
        print(f"{'='*60}")
        
        url = f"{self.base_url}/api/v1/dashboard/{dashboard_id}"
        
        try:
            response = self.session.get(url, headers=self.headers, timeout=30)
            
            if response.status_code == 200:
                dashboard_data = response.json()
                result = dashboard_data.get('result', {})
                
                print(f"✓ Dashboard metadata retrieved")
                print(f"   Title: {result.get('dashboard_title')}")
                
                # Parse position_json to find charts
                position_json = result.get('position_json')
                if position_json:
                    if isinstance(position_json, str):
                        position_json = json.loads(position_json)
                    
                    charts = []
                    for key, value in position_json.items():
                        if value.get('type') == 'CHART':
                            meta = value.get('meta', {})
                            chart_id = meta.get('chartId')
                            chart_name = meta.get('sliceName', 'Unknown')
                            if chart_id:
                                charts.append({'id': chart_id, 'name': chart_name})
                    
                    print(f"   Charts found: {len(charts)}")
                    for chart in charts:
                        print(f"      - {chart['name']} (ID: {chart['id']})")
                    
                    result['charts'] = charts
                
                return result
            else:
                print(f"✗ Failed: {response.status_code}")
                print(f"Response: {response.text[:300]}")
                
        except Exception as e:
            print(f"✗ Error: {str(e)}")
        
        return None
 
 
# Main execution
if __name__ == "__main__":
    try:
        # Chart IDs to fetch
        MODULE_CHART_ID = 14152  # LMS Sample Module Level
        COURSE_CHART_ID = 14151  # LMS Sample Course Level
        
        # Initialize fetcher with environment variables
        print("="*60)
        print("SUPERSET DATA FETCHER")
        print("="*60)
        
        fetcher = SupersetDataFetcher()
        
        if fetcher.login():
            # Optional: Get dashboard details first
            dashboard = fetcher.get_dashboard_details(1272)
            if dashboard:
                # Create lmsData directory if it doesn't exist
                os.makedirs("lmsData", exist_ok=True)
                fetcher.save_to_json(dashboard, "lmsData/dashboard_1272_metadata.json")
            
            print("\n" + "="*60)
            print("FETCHING CHART DATA")
            print("="*60)
            
            # Fetch Module Level chart (14152)
            module_data = fetcher.fetch_chart_detail(MODULE_CHART_ID)
            if module_data:
                fetcher.save_to_json(module_data, "lmsData/module_14152_data.json")
                fetcher.save_to_csv(module_data, "lmsData/module_14152_data.csv")
                
                # Show preview
                if len(module_data) > 0:
                    print(f"\n📋 Module Data Sample (first row):")
                    print(json.dumps(module_data[0], indent=2))
            
            print("\n" + "="*60)
            
            # Fetch Course Level chart (14151)
            course_data = fetcher.fetch_chart_detail(COURSE_CHART_ID)
            if course_data:
                fetcher.save_to_json(course_data, "lmsData/course_14151_data.json")
                fetcher.save_to_csv(course_data, "lmsData/course_14151_data.csv")
                
                # Show preview
                if len(course_data) > 0:
                    print(f"\n📋 Course Data Sample (first row):")
                    print(json.dumps(course_data[0], indent=2))
            
            print("\n" + "="*60)
            print("✅ COMPLETE")
            print("="*60)
            print("\nFiles generated:")
            print("  • lmsData/dashboard_1272_metadata.json")
            print("  • lmsData/module_14152_data.json")
            print("  • lmsData/module_14152_data.csv")
            print("  • lmsData/course_14151_data.json")
            print("  • lmsData/course_14151_data.csv")
        else:
            print("\n❌ Authentication failed")
            print("Please check your credentials in the .env file")
    
    except ValueError as e:
        print(f"\n❌ Error: {str(e)}")
        print("Please make sure you have a valid .env file with the following variables:")
        print("  - SUPERSET_BASE_URL")
        print("  - SUPERSET_USERNAME")
        print("  - SUPERSET_PASSWORD")
    except Exception as e:
        print(f"\n❌ An unexpected error occurred: {str(e)}")