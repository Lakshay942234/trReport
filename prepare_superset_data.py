#!/usr/bin/env python3
"""
Superset Data Preparation Script
Converts JSON dashboard data to formats suitable for Apache Superset
"""

import json
import pandas as pd
import sqlite3
from datetime import datetime
import os

def prepare_data_for_superset(json_file='dashboard_data.json', output_dir='superset_data'):
    """Convert JSON data to formats suitable for Superset"""

    print("🔄 Preparing data for Superset...")

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Load JSON data
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    print(f"📊 Loaded data with {len(data.get('alerts', []))} alerts")

    # 1. Create alerts CSV
    alerts_data = []
    for alert in data['alerts']:
        row = {
            'timestamp': alert['timestamp'],
            'severity': alert['severity'],
            'category': alert['category'],
            'message': alert['message'],
            'batch': alert.get('details', {}).get('batch', 'Unknown'),
            'empid': alert.get('details', {}).get('empid', ''),
            'fullname': alert.get('details', {}).get('fullname', ''),
            'attendance_percentage': alert.get('details', {}).get('attendance_percentage', 0),
            'present_days': alert.get('details', {}).get('present_days', 0),
            'absent_days': alert.get('details', {}).get('absent_days', 0),
            'working_days': alert.get('details', {}).get('working_days', 0)
        }
        alerts_data.append(row)

    alerts_df = pd.DataFrame(alerts_data)
    alerts_csv = os.path.join(output_dir, 'alerts.csv')
    alerts_df.to_csv(alerts_csv, index=False)
    print(f"✅ Created alerts CSV: {len(alerts_df)} rows")

    # 2. Create batch details CSV
    batch_data = []
    for batch_name, details in data.get('batch_details', {}).items():
        row = {
            'batch_name': batch_name,
            'total_alerts': details['total_alerts'],
            'start_date': details.get('start_date', 'Unknown'),
            'trainee_attendance_alerts': details['by_category'].get('Trainee Attendance', 0),
            'batch_attendance_alerts': details['by_category'].get('Batch Attendance', 0),
            'trainer_attendance_alerts': details['by_category'].get('Trainer Attendance', 0),
            'red_alerts': details['by_severity'].get('RED', 0),
            'yellow_alerts': details['by_severity'].get('YELLOW', 0)
        }
        batch_data.append(row)

    batch_df = pd.DataFrame(batch_data)
    batch_csv = os.path.join(output_dir, 'batch_details.csv')
    batch_df.to_csv(batch_csv, index=False)
    print(f"✅ Created batch details CSV: {len(batch_df)} rows")

    # 3. Create summary metrics CSV
    summary_data = []
    for category, count in data['summary']['by_category'].items():
        summary_data.append({
            'metric_type': 'by_category',
            'metric_name': category,
            'value': count
        })

    for severity, count in data['summary']['by_severity'].items():
        summary_data.append({
            'metric_type': 'by_severity',
            'metric_name': severity,
            'value': count
        })

    for batch, count in data['summary']['by_batch'].items():
        summary_data.append({
            'metric_type': 'by_batch',
            'metric_name': batch,
            'value': count
        })

    summary_df = pd.DataFrame(summary_data)
    summary_csv = os.path.join(output_dir, 'summary_metrics.csv')
    summary_df.to_csv(summary_csv, index=False)
    print(f"✅ Created summary metrics CSV: {len(summary_df)} rows")

    # 4. Create SQLite database
    db_file = os.path.join(output_dir, 'training_data.db')
    conn = sqlite3.connect(db_file)

    # Create alerts table
    alerts_df.to_sql('alerts', conn, if_exists='replace', index=False)

    # Create batch_details table
    batch_df.to_sql('batch_details', conn, if_exists='replace', index=False)

    # Create summary_metrics table
    summary_df.to_sql('summary_metrics', conn, if_exists='replace', index=False)

    # Create batch_start_dates table
    start_dates_data = []
    for batch, date in data.get('batch_start_dates', {}).items():
        start_dates_data.append({
            'batch_name': batch,
            'start_date': date
        })

    if start_dates_data:
        start_dates_df = pd.DataFrame(start_dates_data)
        start_dates_df.to_sql('batch_start_dates', conn, if_exists='replace', index=False)
        print(f"✅ Created batch start dates table: {len(start_dates_df)} rows")

    conn.close()
    print(f"✅ Created SQLite database: {db_file}")

    # 5. Create a metadata file
    metadata = {
        'generated_at': datetime.now().isoformat(),
        'source_file': json_file,
        'total_alerts': len(data.get('alerts', [])),
        'total_batches': len(data.get('batch_details', {})),
        'tables_created': ['alerts', 'batch_details', 'summary_metrics', 'batch_start_dates'],
        'csv_files': ['alerts.csv', 'batch_details.csv', 'summary_metrics.csv'],
        'database_file': 'training_data.db'
    }

    metadata_file = os.path.join(output_dir, 'metadata.json')
    with open(metadata_file, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"✅ Created metadata file: {metadata_file}")
    print(f"\n🎯 Data preparation complete! Files saved to: {output_dir}")
    print("\n📋 Ready for Superset import:")
    print(f"   CSV files: {output_dir}/*.csv")
    print(f"   SQLite DB: {db_file}")
    print(f"   Metadata: {metadata_file}")

    return output_dir

if __name__ == "__main__":
    prepare_data_for_superset()
