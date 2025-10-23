import json
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any
from collections import defaultdict
import pandas as pd
 
class AttendanceAlertSystem:
    def __init__(self, hrms_file: str):
        """
        Initialize Attendance Alert System (HRMS data only)
        
        Args:
            hrms_file: Path to HRMS/Sampark data JSON
        """
        self.hrms_data = []
        self.alerts = []
        
        # Load data
        self.load_hrms_data(hrms_file)
        
        # Alert thresholds
        self.thresholds = {
            'trainee_attendance_min': 90.0,
            'trainee_absent_days_max': 2,
            'batch_attendance_min': 70.0,
            'trainer_attendance_min': 90.0
        }
    
    def load_hrms_data(self, hrms_file: str):
        """Load HRMS data"""
        print("\n" + "="*60)
        print("LOADING DATA")
        print("="*60)
        
        try:
            if os.path.exists(hrms_file):
                with open(hrms_file, 'r', encoding='utf-8') as f:
                    hrms_json = json.load(f)
                    # Handle nested structure
                    if isinstance(hrms_json, dict) and 'data' in hrms_json:
                        self.hrms_data = hrms_json['data']
                    elif isinstance(hrms_json, list):
                        self.hrms_data = hrms_json
                    else:
                        self.hrms_data = [hrms_json]
                print(f"✓ Loaded {len(self.hrms_data)} HRMS records")
                
                # Print data summary
                dates = set()
                batches = set()
                trainees = set()
                for record in self.hrms_data:
                    if record.get('attendance_date'):
                        dates.add(record.get('attendance_date'))
                    if record.get('batch_number'):
                        batches.add(record.get('batch_number'))
                    if record.get('empid'):
                        trainees.add(record.get('empid'))
                
                print(f"  • Date range: {len(dates)} days")
                print(f"  • Batches: {len(batches)}")
                print(f"  • Trainees: {len(trainees)}")
            else:
                print(f"⚠ HRMS file not found: {hrms_file}")
                
        except Exception as e:
            print(f"✗ Error loading data: {str(e)}")
            import traceback
            traceback.print_exc()
    
    def add_alert(self, severity: str, category: str, message: str, details: Dict = None):
        """Add an alert to the list"""
        alert = {
            'timestamp': datetime.now().isoformat(),
            'severity': severity,  # 'RED', 'YELLOW'
            'category': category,
            'message': message,
            'details': details or {}
        }
        self.alerts.append(alert)
    
    def get_batch_date_ranges(self):
        """Get start dates for each batch"""
        batch_dates = {}
        for record in self.hrms_data:
            batch = record.get('batch_number')
            start_date = record.get('start_date')
            if batch and start_date:
                if batch not in batch_dates:
                    batch_dates[batch] = start_date
                else:
                    # Keep the earliest start date
                    if start_date < batch_dates[batch]:
                        batch_dates[batch] = start_date
        return batch_dates
    
    def is_valid_attendance_date(self, attendance_date: str, batch_start_date: str) -> bool:
        """Check if attendance date is within valid range (batch start to yesterday)"""
        try:
            att_date = datetime.strptime(attendance_date, '%Y-%m-%d').date()
            start_date = datetime.strptime(batch_start_date, '%Y-%m-%d').date()
            yesterday = datetime.now().date() - timedelta(days=1)
            
            return start_date <= att_date <= yesterday
        except:
            return True  # If date parsing fails, include the record
    
    # ==================== ATTENDANCE ALERTS ====================
    
    def check_trainee_attendance(self):
        """
        Alert 1: Raise alarm if trainee is absent for 2+ days or has <90% attendance
        Calculates from batch start date to yesterday (present date - 1)
        """
        print("\n🔍 Checking trainee attendance...")
        
        # Get batch date ranges
        batch_dates = self.get_batch_date_ranges()
        yesterday = datetime.now().date() - timedelta(days=1)
        print(f"   Calculating attendance from batch start date to {yesterday}")
        
        # Group by trainee (empid)
        trainee_attendance = defaultdict(lambda: {
            'present': 0,
            'absent': 0,
            'week_off': 0,
            'dates': [],
            'absent_dates': [],
            'fullname': '',
            'batch': '',
            'batch_start_date': None
        })
        
        for record in self.hrms_data:
            empid = record.get('empid')
            fullname = record.get('fullname')
            attendance_status = record.get('attendance_status')
            attendance_date = record.get('attendance_date')
            batch_number = record.get('batch_number')
            start_date = record.get('start_date')
            
            if not empid or not attendance_status or not attendance_date:
                continue
            
            # Filter by date range: batch start to yesterday
            batch_start = batch_dates.get(batch_number, start_date)
            if batch_start and not self.is_valid_attendance_date(attendance_date, batch_start):
                continue
            
            # Update trainee info
            trainee_attendance[empid]['fullname'] = fullname or empid
            trainee_attendance[empid]['batch'] = batch_number or 'N/A'
            trainee_attendance[empid]['batch_start_date'] = batch_start
            trainee_attendance[empid]['dates'].append(attendance_date)
            
            # Count attendance by status
            status_upper = attendance_status.upper()
            if status_upper in ['P', 'PRESENT', 'FHD', 'SHD']:  # FHD=Full Half Day, SHD=Second Half Day
                trainee_attendance[empid]['present'] += 1
            elif status_upper in ['A', 'AB', 'ABSENT', 'L', 'NCNS']:  # L=Leave, NCNS=No Call No Show
                trainee_attendance[empid]['absent'] += 1
                trainee_attendance[empid]['absent_dates'].append(attendance_date)
            elif status_upper in ['WO', 'WEEK_OFF', 'WEEKOFF']:
                trainee_attendance[empid]['week_off'] += 1
        
        # Check each trainee
        alerts_generated = 0
        for empid, data in trainee_attendance.items():
            # Calculate working days (exclude week offs)
            working_days = data['present'] + data['absent']
            if working_days == 0:
                continue
            
            attendance_pct = (data['present'] / working_days) * 100
            
            # Alert if absent 2+ days
            if data['absent'] >= self.thresholds['trainee_absent_days_max']:
                self.add_alert(
                    severity='YELLOW',
                    category='Trainee Attendance',
                    message=f"{data['fullname']} (ID: {empid}) absent for {data['absent']} days",
                    details={
                        'empid': empid,
                        'fullname': data['fullname'],
                        'batch': data['batch'],
                        'absent_days': data['absent'],
                        'absent_dates': data['absent_dates'],
                        'present_days': data['present'],
                        'working_days': working_days,
                        'attendance_percentage': round(attendance_pct, 2)
                    }
                )
                alerts_generated += 1
            
            # Alert if attendance < 90%
            if attendance_pct < self.thresholds['trainee_attendance_min']:
                self.add_alert(
                    severity='YELLOW',
                    category='Trainee Attendance',
                    message=f"{data['fullname']} (ID: {empid}) attendance below 90% ({attendance_pct:.1f}%)",
                    details={
                        'empid': empid,
                        'fullname': data['fullname'],
                        'batch': data['batch'],
                        'attendance_percentage': round(attendance_pct, 2),
                        'present_days': data['present'],
                        'absent_days': data['absent'],
                        'working_days': working_days
                    }
                )
                alerts_generated += 1
        
        print(f"✓ Checked {len(trainee_attendance)} trainees - {alerts_generated} alerts generated")
    
    def check_batch_attendance(self):
        """
        Alert 2: Raise alarm if batch attendance is below 70% on any day
        Calculates from batch start date to yesterday (present date - 1)
        """
        print("\n🔍 Checking batch attendance by day...")
        
        # Get batch date ranges
        batch_dates = self.get_batch_date_ranges()
        yesterday = datetime.now().date() - timedelta(days=1)
        print(f"   Calculating attendance from batch start date to {yesterday}")
        
        # Group by batch and date
        batch_daily_attendance = defaultdict(lambda: defaultdict(lambda: {
            'present': 0,
            'absent': 0,
            'total_working': 0,
            'trainees': set()
        }))
        
        for record in self.hrms_data:
            batch = record.get('batch_number')
            date = record.get('attendance_date')
            status = record.get('attendance_status')
            empid = record.get('empid')
            start_date = record.get('start_date')
            
            if not batch or not date or not status or not empid:
                continue
            
            # Filter by date range: batch start to yesterday
            batch_start = batch_dates.get(batch, start_date)
            if batch_start and not self.is_valid_attendance_date(date, batch_start):
                continue
            
            # Count only working days (exclude week offs)
            status_upper = status.upper()
            if status_upper not in ['WO', 'WEEK_OFF', 'WEEKOFF']:
                batch_daily_attendance[batch][date]['total_working'] += 1
                batch_daily_attendance[batch][date]['trainees'].add(empid)
                
                if status_upper in ['P', 'PRESENT', 'FHD', 'SHD']:  # Include half-day attendance
                    batch_daily_attendance[batch][date]['present'] += 1
                elif status_upper in ['A', 'AB', 'ABSENT', 'L', 'NCNS']:  # Include leave and no-shows
                    batch_daily_attendance[batch][date]['absent'] += 1
        
        # Check each batch-date combination
        alerts_generated = 0
        for batch, dates in batch_daily_attendance.items():
            for date, counts in dates.items():
                if counts['total_working'] == 0:
                    continue
                
                attendance_pct = (counts['present'] / counts['total_working']) * 100
                
                if attendance_pct < self.thresholds['batch_attendance_min']:
                    self.add_alert(
                        severity='YELLOW',
                        category='Batch Attendance',
                        message=f"Batch '{batch}' attendance below 70% on {date} ({attendance_pct:.1f}%)",
                        details={
                            'batch': batch,
                            'date': date,
                            'attendance_percentage': round(attendance_pct, 2),
                            'present': counts['present'],
                            'absent': counts['absent'],
                            'total_working': counts['total_working'],
                            'trainees_count': len(counts['trainees'])
                        }
                    )
                    alerts_generated += 1
        
        total_checks = sum(len(dates) for dates in batch_daily_attendance.values())
        print(f"✓ Checked {len(batch_daily_attendance)} batches across {total_checks} days - {alerts_generated} alerts generated")
    
    def check_trainer_attendance(self):
        """
        Alert 3: Raise alarm if trainer attendance is less than 90% in batch
        Calculates from batch start date to yesterday (present date - 1)
        """
        print("\n🔍 Checking trainer attendance...")
        
        # Get batch date ranges
        batch_dates = self.get_batch_date_ranges()
        yesterday = datetime.now().date() - timedelta(days=1)
        print(f"   Calculating attendance from batch start date to {yesterday}")
        
        # First, get all unique working days per batch
        batch_working_days = defaultdict(set)
        for record in self.hrms_data:
            batch = record.get('batch_number')
            date = record.get('attendance_date')
            status = record.get('attendance_status')
            start_date = record.get('start_date')
            
            if batch and date and status:
                # Filter by date range: batch start to yesterday
                batch_start = batch_dates.get(batch, start_date)
                if batch_start and not self.is_valid_attendance_date(date, batch_start):
                    continue
                
                # Only count working days (not week offs)
                status_upper = status.upper()
                if status_upper not in ['WO', 'WEEK_OFF', 'WEEKOFF']:
                    batch_working_days[batch].add(date)
        
        # Now track which days each trainer was present for each batch
        trainer_batch_attendance = defaultdict(lambda: defaultdict(set))
        
        for record in self.hrms_data:
            trainer = record.get('trainer_name')
            batch = record.get('batch_number')
            date = record.get('attendance_date')
            status = record.get('attendance_status')
            start_date = record.get('start_date')
            
            if trainer and batch and date and status:
                # Filter by date range: batch start to yesterday
                batch_start = batch_dates.get(batch, start_date)
                if batch_start and not self.is_valid_attendance_date(date, batch_start):
                    continue
                
                # Trainer is considered present if there's a record for that day
                # (they're marking attendance for their batch)
                status_upper = status.upper()
                if status_upper not in ['WO', 'WEEK_OFF', 'WEEKOFF']:
                    trainer_batch_attendance[trainer][batch].add(date)
        
        # Check each trainer-batch combination
        alerts_generated = 0
        for trainer, batches in trainer_batch_attendance.items():
            for batch, present_dates in batches.items():
                total_batch_working_days = len(batch_working_days[batch])
                trainer_present_days = len(present_dates)
                
                if total_batch_working_days == 0:
                    continue
                
                attendance_pct = (trainer_present_days / total_batch_working_days) * 100
                
                if attendance_pct < self.thresholds['trainer_attendance_min']:
                    self.add_alert(
                        severity='YELLOW',
                        category='Trainer Attendance',
                        message=f"Trainer {trainer} attendance below 90% in batch '{batch}' ({attendance_pct:.1f}%)",
                        details={
                            'trainer': trainer,
                            'batch': batch,
                            'attendance_percentage': round(attendance_pct, 2),
                            'present_days': trainer_present_days,
                            'total_working_days': total_batch_working_days
                        }
                    )
                    alerts_generated += 1
        
        print(f"✓ Checked {len(trainer_batch_attendance)} trainers - {alerts_generated} alerts generated")
    
    # ==================== MAIN EXECUTION ====================
    
    def run_all_checks(self):
        """Run all attendance alert checks"""
        print("\n" + "="*60)
        print("RUNNING ATTENDANCE ALERT CHECKS")
        print("="*60)
        
        self.alerts = []  # Reset alerts
        
        # Attendance alerts
        self.check_trainee_attendance()
        self.check_batch_attendance()
        self.check_trainer_attendance()
        
        print("\n" + "="*60)
        print(f"✅ ALERT CHECK COMPLETE - {len(self.alerts)} alerts generated")
        print("="*60)
        
        return self.alerts
    
    def group_alerts_by_batch(self):
        """Group alerts by batch number"""
        batch_alerts = defaultdict(list)
        unassigned_alerts = []
        
        for alert in self.alerts:
            batch = alert.get('details', {}).get('batch')
            if batch and batch != 'N/A':
                batch_alerts[batch].append(alert)
            else:
                unassigned_alerts.append(alert)
        
        return dict(batch_alerts), unassigned_alerts
    
    def generate_report(self, output_folder: str = 'alerts'):
        """Generate alert reports including batch-wise reports"""
        print("\n" + "="*60)
        print("GENERATING ALERT REPORTS")
        print("="*60)
        
        # Create output folder
        os.makedirs(output_folder, exist_ok=True)
        
        # Categorize alerts
        by_category = defaultdict(list)
        for alert in self.alerts:
            by_category[alert['category']].append(alert)
        
        # Group alerts by batch
        batch_alerts, unassigned_alerts = self.group_alerts_by_batch()
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save overall JSON report
        report = {
            'generated_at': datetime.now().isoformat(),
            'summary': {
                'total_alerts': len(self.alerts),
                'by_category': {cat: len(alerts) for cat, alerts in by_category.items()},
                'by_batch': {batch: len(alerts) for batch, alerts in batch_alerts.items()},
                'unassigned_alerts': len(unassigned_alerts)
            },
            'alerts': self.alerts
        }
        
        json_file = os.path.join(output_folder, f'alert_report_{timestamp}.json')
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print(f"✓ Saved overall JSON report: {json_file}")
        
        # Save batch-wise JSON reports
        batch_json_files = []
        for batch, alerts in batch_alerts.items():
            batch_report = {
                'generated_at': datetime.now().isoformat(),
                'batch': batch,
                'summary': {
                    'total_alerts': len(alerts),
                    'by_category': {}
                },
                'alerts': alerts
            }
            
            # Count by category for this batch
            for alert in alerts:
                category = alert['category']
                batch_report['summary']['by_category'][category] = \
                    batch_report['summary']['by_category'].get(category, 0) + 1
            
            batch_json_file = os.path.join(output_folder, f'alert_report_batch_{batch}_{timestamp}.json')
            with open(batch_json_file, 'w', encoding='utf-8') as f:
                json.dump(batch_report, f, indent=2, ensure_ascii=False)
            batch_json_files.append(batch_json_file)
        
        if batch_json_files:
            print(f"✓ Saved {len(batch_json_files)} batch-wise JSON reports")
        
        # Save overall CSV report
        csv_file = None
        if self.alerts:
            # Flatten alerts for CSV
            csv_data = []
            for alert in self.alerts:
                row = {
                    'timestamp': alert['timestamp'],
                    'severity': alert['severity'],
                    'category': alert['category'],
                    'message': alert['message']
                }
                # Add details as separate columns
                if alert.get('details'):
                    for key, value in alert['details'].items():
                        if not isinstance(value, (list, dict)):
                            row[key] = value
                csv_data.append(row)
            
            df = pd.DataFrame(csv_data)
            csv_file = os.path.join(output_folder, f'alert_report_{timestamp}.csv')
            df.to_csv(csv_file, index=False, encoding='utf-8')
            print(f"✓ Saved overall CSV report: {csv_file}")
        
        # Save batch-wise CSV reports
        batch_csv_files = []
        for batch, alerts in batch_alerts.items():
            csv_data = []
            for alert in alerts:
                row = {
                    'timestamp': alert['timestamp'],
                    'severity': alert['severity'],
                    'category': alert['category'],
                    'message': alert['message']
                }
                if alert.get('details'):
                    for key, value in alert['details'].items():
                        if not isinstance(value, (list, dict)):
                            row[key] = value
                csv_data.append(row)
            
            if csv_data:
                df = pd.DataFrame(csv_data)
                batch_csv_file = os.path.join(output_folder, f'alert_report_batch_{batch}_{timestamp}.csv')
                df.to_csv(batch_csv_file, index=False, encoding='utf-8')
                batch_csv_files.append(batch_csv_file)
        
        if batch_csv_files:
            print(f"✓ Saved {len(batch_csv_files)} batch-wise CSV reports")
        
        # Print summary
        self.print_summary()
        
        return json_file, csv_file
    
    def generate_dashboard_data(self, output_file: str = 'dashboard_data.json'):
        """Generate dashboard data file for the web dashboard"""
        print("\n" + "="*60)
        print("GENERATING DASHBOARD DATA")
        print("="*60)
        
        # Group alerts by batch
        batch_alerts, unassigned_alerts = self.group_alerts_by_batch()
        
        # Get batch start dates
        batch_date_ranges = self.get_batch_date_ranges()
        
        # Create dashboard data structure
        dashboard_data = {
            'generated_at': datetime.now().isoformat(),
            'summary': {
                'total_alerts': len(self.alerts),
                'by_category': {},
                'by_batch': {batch: len(alerts) for batch, alerts in batch_alerts.items()},
                'by_severity': {'RED': 0, 'YELLOW': 0}
            },
            'alerts': self.alerts,
            'batch_details': {},
            'batch_start_dates': batch_date_ranges
        }
        
        # Count by category and severity
        for alert in self.alerts:
            category = alert['category']
            dashboard_data['summary']['by_category'][category] = \
                dashboard_data['summary']['by_category'].get(category, 0) + 1
            
            severity = alert['severity']
            dashboard_data['summary']['by_severity'][severity] += 1
        
        # Add batch details
        for batch, alerts in batch_alerts.items():
            dashboard_data['batch_details'][batch] = {
                'total_alerts': len(alerts),
                'by_category': {},
                'by_severity': {'RED': 0, 'YELLOW': 0},
                'start_date': batch_date_ranges.get(batch, 'N/A')
            }
            
            for alert in alerts:
                cat = alert['category']
                dashboard_data['batch_details'][batch]['by_category'][cat] = \
                    dashboard_data['batch_details'][batch]['by_category'].get(cat, 0) + 1
                
                sev = alert['severity']
                dashboard_data['batch_details'][batch]['by_severity'][sev] += 1
        
        # Save dashboard data
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(dashboard_data, f, indent=2, ensure_ascii=False)
        
        print(f"✓ Dashboard data saved to {output_file}")
        print(f"   Total alerts: {dashboard_data['summary']['total_alerts']}")
        print(f"   Batches: {len(batch_alerts)}")
        print(f"   Open dashboard.html in a browser to view")
        
        return output_file
    
    def print_summary(self):
        """Print alert summary to console with batch-wise breakdown"""
        print("\n" + "="*60)
        print("ALERT SUMMARY")
        print("="*60)
        
        if not self.alerts:
            print("✓ No alerts - all attendance metrics within acceptable ranges!")
            return
        
        # Group by category
        by_category = defaultdict(list)
        for alert in self.alerts:
            by_category[alert['category']].append(alert)
        
        # Group by batch
        batch_alerts, unassigned_alerts = self.group_alerts_by_batch()
        
        print(f"\nTotal Alerts: {len(self.alerts)}")
        
        print("\nBy Category:")
        for category, alerts in sorted(by_category.items()):
            print(f"  • {category}: {len(alerts)}")
        
        print("\nBy Batch:")
        if batch_alerts:
            for batch in sorted(batch_alerts.keys()):
                alerts = batch_alerts[batch]
                print(f"  • Batch {batch}: {len(alerts)} alerts")
                # Show category breakdown for each batch
                batch_categories = defaultdict(int)
                for alert in alerts:
                    batch_categories[alert['category']] += 1
                for category, count in sorted(batch_categories.items()):
                    print(f"      - {category}: {count}")
        else:
            print("  • No batch-specific alerts")
        
        if unassigned_alerts:
            print(f"  • Unassigned/General: {len(unassigned_alerts)} alerts")
        
        print("\n" + "-"*60)
        print("TOP 10 ALERTS:")
        print("-"*60)
        
        for i, alert in enumerate(self.alerts[:10], 1):
            emoji = "🔴" if alert['severity'] == 'RED' else "🟡"
            batch = alert.get('details', {}).get('batch', 'N/A')
            print(f"\n{i}. {emoji} [{alert['category']}] [Batch: {batch}]")
            print(f"   {alert['message']}")
 
 
# Main execution
if __name__ == "__main__":
    print("\n" + "="*60)
    print("ATTENDANCE ALERT SYSTEM")
    print("="*60)
    
    # File path
    HRMS_FILE = "samparkData/sampark_training_2025-10-01_to_2025-10-10.json"
    
    # Initialize alert system
    alert_system = AttendanceAlertSystem(hrms_file=HRMS_FILE)
    
    # Run all checks
    alerts = alert_system.run_all_checks()
    
    # Generate reports
    alert_system.generate_report()
    
    # Generate dashboard data
    alert_system.generate_dashboard_data()
    
    print("\n" + "="*60)
    print("✅ COMPLETE")
    print("="*60)
    print("\n👉 Open dashboard.html in your browser to view the interactive dashboard")
 
 