#!/usr/bin/env python3
"""
Enhanced Streamlit Dashboard for Training Attendance Alerts
Modern, interactive dashboard with advanced visualizations and analytics
"""

import streamlit as st
import pandas as pd
import json
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import os
from pathlib import Path

# Page configuration
st.set_page_config(
    page_title="Training Alerts Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced Custom CSS with animations and modern design
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

* {
    font-family: 'Inter', sans-serif;
}

.main-header {
    font-size: 2.8rem;
    font-weight: 700;
    text-align: center;
    margin-bottom: 2rem;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 50%, #f093fb 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: gradient 3s ease infinite;
    background-size: 200% 200%;
}

@keyframes gradient {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

.metric-card {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 1.5rem;
    border-radius: 16px;
    text-align: center;
    box-shadow: 0 10px 40px rgba(102, 126, 234, 0.3);
    transition: transform 0.3s ease, box-shadow 0.3s ease;
    cursor: pointer;
}

.metric-card:hover {
    transform: translateY(-5px);
    box-shadow: 0 15px 50px rgba(102, 126, 234, 0.4);
}

.metric-value {
    font-size: 2.8rem;
    font-weight: 700;
    margin-bottom: 0.5rem;
    text-shadow: 2px 2px 4px rgba(0,0,0,0.1);
}

.metric-label {
    font-size: 1rem;
    opacity: 0.95;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

.batch-card {
    background: white;
    padding: 1.8rem;
    border-radius: 16px;
    border-left: 5px solid #667eea;
    box-shadow: 0 8px 25px rgba(0,0,0,0.08);
    margin-bottom: 1.5rem;
    transition: all 0.3s ease;
}

.batch-card:hover {
    box-shadow: 0 12px 35px rgba(0,0,0,0.12);
    transform: translateX(5px);
}

.alert-item {
    background: linear-gradient(135deg, #fff 0%, #f8f9fa 100%);
    padding: 1.2rem;
    border-radius: 12px;
    border-left: 4px solid #ffc107;
    margin-bottom: 0.8rem;
    box-shadow: 0 4px 15px rgba(0,0,0,0.05);
    transition: all 0.2s ease;
}

.alert-item:hover {
    box-shadow: 0 6px 20px rgba(0,0,0,0.1);
    transform: translateX(3px);
}

.stat-badge {
    display: inline-block;
    padding: 0.4rem 0.8rem;
    border-radius: 20px;
    font-size: 0.85rem;
    font-weight: 600;
    margin: 0.2rem;
}

.trend-indicator {
    display: inline-flex;
    align-items: center;
    font-size: 0.9rem;
    font-weight: 600;
    margin-top: 0.5rem;
}

.section-header {
    font-size: 1.5rem;
    font-weight: 600;
    color: #2d3748;
    margin: 2rem 0 1rem 0;
    padding-bottom: 0.5rem;
    border-bottom: 3px solid #667eea;
}

.info-box {
    background: linear-gradient(135deg, #e0e7ff 0%, #f5f3ff 100%);
    padding: 1.2rem;
    border-radius: 12px;
    border-left: 4px solid #667eea;
    margin: 1rem 0;
}

.stButton>button {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    border: none;
    border-radius: 8px;
    padding: 0.6rem 1.5rem;
    font-weight: 600;
    transition: all 0.3s ease;
}

.stButton>button:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(102, 126, 234, 0.3);
}
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=300)  # Cache for 5 minutes
def load_data():
    """Load and cache dashboard data with error handling"""
    try:
        file_path = Path('dashboard_data.json')
        if not file_path.exists():
            st.error("⚠️ dashboard_data.json not found. Please ensure the file exists.")
            return None, None, None, None
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Convert to DataFrames with proper data types
        alerts_df = pd.DataFrame(data.get('alerts', []))
        if not alerts_df.empty:
            alerts_df['timestamp'] = pd.to_datetime(alerts_df['timestamp'])
            
        batch_details = data.get('batch_details', {})
        batch_start_dates = data.get('batch_start_dates', {})

        return data, alerts_df, batch_details, batch_start_dates
    except json.JSONDecodeError as e:
        st.error(f"❌ Error parsing JSON file: {e}")
        return None, None, None, None
    except Exception as e:
        st.error(f"❌ Unexpected error loading data: {e}")
        return None, None, None, None

def calculate_trend(alerts_df, days=7):
    """Calculate alert trends over time"""
    if alerts_df.empty:
        return 0, "neutral"
    
    now = datetime.now()
    recent = alerts_df[alerts_df['timestamp'] >= now - timedelta(days=days)]
    previous = alerts_df[(alerts_df['timestamp'] >= now - timedelta(days=days*2)) & 
                         (alerts_df['timestamp'] < now - timedelta(days=days))]
    
    recent_count = len(recent)
    previous_count = len(previous)
    
    if previous_count == 0:
        return 0, "neutral"
    
    change = ((recent_count - previous_count) / previous_count) * 100
    trend = "up" if change > 5 else "down" if change < -5 else "neutral"
    
    return round(change, 1), trend


def create_batch_comparison(batch_details):
    """Create batch comparison visualization"""
    if not batch_details:
        return None
    
    batches = list(batch_details.keys())
    total_alerts = [details['total_alerts'] for details in batch_details.values()]
    critical = [details['by_severity'].get('RED', 0) for details in batch_details.values()]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        name='Total Alerts',
        x=batches,
        y=total_alerts,
        marker_color='#667eea',
        hovertemplate='%{x}<br>Total: %{y}<extra></extra>'
    ))
    
    fig.add_trace(go.Bar(
        name='Critical',
        x=batches,
        y=critical,
        marker_color='#dc3545',
        hovertemplate='%{x}<br>Critical: %{y}<extra></extra>'
    ))
    
    fig.update_layout(
        height=350,
        barmode='group',
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        font=dict(size=12),
        xaxis_title="Batch",
        yaxis_title="Number of Alerts",
        showlegend=True
    )
    
    return fig

def export_filtered_data(filtered_alerts):
    """Export filtered alerts as CSV"""
    if filtered_alerts.empty:
        return None
    
    export_df = filtered_alerts.copy()
    export_df['timestamp'] = export_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
    export_df['batch'] = export_df['details'].apply(
        lambda x: x.get('batch', 'Unknown') if isinstance(x, dict) else 'Unknown'
    )
    export_df['attendance'] = export_df['details'].apply(
        lambda x: x.get('attendance_percentage', 0) if isinstance(x, dict) else 0
    )
    
    export_columns = ['timestamp', 'severity', 'category', 'batch', 'attendance', 'message']
    return export_df[export_columns].to_csv(index=False)

def main():
    st.markdown('<h1 class="main-header">📊 Training Attendance Alerts Dashboard</h1>', unsafe_allow_html=True)

    # Load data
    data, alerts_df, batch_details, batch_start_dates = load_data()

    if data is None or alerts_df is None:
        st.stop()

    # Sidebar with enhanced filters
    with st.sidebar:
        st.image("https://via.placeholder.com/200x80/667eea/ffffff?text=Training+Alerts", use_container_width=True)
        st.markdown("### 🔍 Filter Controls")
        
        # Quick stats in sidebar
        st.markdown("---")
        st.markdown("#### 📈 Quick Stats")
        st.metric("Total Alerts", len(alerts_df))
        
        if not alerts_df.empty:
            trend_change, trend_dir = calculate_trend(alerts_df)
            trend_emoji = "📈" if trend_dir == "up" else "📉" if trend_dir == "down" else "➡️"
            st.metric("7-Day Trend", f"{trend_change:+.1f}%", delta=None, 
                     help=f"Change in alerts compared to previous week {trend_emoji}")
        
        st.markdown("---")

        # Category filter
        categories = ['All'] + sorted(list(data.get('summary', {}).get('by_category', {}).keys()))
        selected_category = st.selectbox('📂 Alert Category', categories)

        # Severity filter
        severities = ['All', 'RED', 'YELLOW']
        selected_severity = st.selectbox('⚠️ Severity Level', severities)

        # Batch filter
        batches = ['All'] + sorted(list(batch_details.keys()))
        selected_batch = st.selectbox('🏫 Batch', batches)

        # Date range filter
        st.markdown("### 📅 Date Range")
        if not alerts_df.empty:
            min_date = alerts_df['timestamp'].min().date()
            max_date = alerts_df['timestamp'].max().date()
            date_range = st.date_input(
                "Select dates",
                value=[min_date, max_date],
                min_value=min_date,
                max_value=max_date
            )
        
        st.markdown("---")
        
        # Refresh button
        if st.button("🔄 Refresh Data", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    # Apply filters
    filtered_alerts = alerts_df.copy()
    
    if selected_category != 'All':
        filtered_alerts = filtered_alerts[filtered_alerts['category'] == selected_category]
    
    if selected_severity != 'All':
        filtered_alerts = filtered_alerts[filtered_alerts['severity'] == selected_severity]
    
    if selected_batch != 'All':
        filtered_alerts = filtered_alerts[filtered_alerts['details'].apply(
            lambda x: x.get('batch') == selected_batch if isinstance(x, dict) else False
        )]
    
    if not alerts_df.empty and len(date_range) == 2:
        filtered_alerts = filtered_alerts[
            (filtered_alerts['timestamp'].dt.date >= date_range[0]) &
            (filtered_alerts['timestamp'].dt.date <= date_range[1])
        ]

    # Key Metrics Row
    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{len(filtered_alerts)}</div>
            <div class="metric-label">Total Alerts</div>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        red_alerts = len(filtered_alerts[filtered_alerts['severity'] == 'RED'])
        st.markdown(f"""
        <div class="metric-card" style="background: linear-gradient(135deg, #dc3545 0%, #c82333 100%);">
            <div class="metric-value">{red_alerts}</div>
            <div class="metric-label">Critical</div>
        </div>
        """, unsafe_allow_html=True)

    with col3:
        yellow_alerts = len(filtered_alerts[filtered_alerts['severity'] == 'YELLOW'])
        st.markdown(f"""
        <div class="metric-card" style="background: linear-gradient(135deg, #ffc107 0%, #e0a800 100%);">
            <div class="metric-value">{yellow_alerts}</div>
            <div class="metric-label">Warnings</div>
        </div>
        """, unsafe_allow_html=True)

    with col4:
        unique_batches = len(set([alert.get('details', {}).get('batch')
                                 for alert in filtered_alerts.to_dict('records')
                                 if alert.get('details', {}).get('batch')]))
        st.markdown(f"""
        <div class="metric-card" style="background: linear-gradient(135deg, #28a745 0%, #218838 100%);">
            <div class="metric-value">{unique_batches}</div>
            <div class="metric-label">Active Batches</div>
        </div>
        """, unsafe_allow_html=True)

    with col5:
        avg_attendance = filtered_alerts['details'].apply(
            lambda x: x.get('attendance_percentage') if isinstance(x, dict) and x.get('attendance_percentage') else None
        ).mean()
        avg_attendance = round(avg_attendance, 1) if not pd.isna(avg_attendance) else 0
        st.markdown(f"""
        <div class="metric-card" style="background: linear-gradient(135deg, #17a2b8 0%, #138496 100%);">
            <div class="metric-value">{avg_attendance}%</div>
            <div class="metric-label">Avg Attendance</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("---")

    # Charts Row
    col1, col2 = st.columns(2)

    with col1:
        st.markdown('<div class="section-header">📊 Category Distribution</div>', unsafe_allow_html=True)
        
        if not filtered_alerts.empty:
            category_counts = filtered_alerts['category'].value_counts()
            fig_category = px.pie(
                values=category_counts.values,
                names=category_counts.index,
                color_discrete_sequence=px.colors.qualitative.Set3,
                hole=0.5
            )
            fig_category.update_traces(
                textposition='inside',
                textinfo='percent+label',
                hovertemplate='%{label}<br>Count: %{value}<br>Percentage: %{percent}<extra></extra>'
            )
            fig_category.update_layout(
                height=350,
                showlegend=True,
                font=dict(size=12),
                plot_bgcolor='rgba(0,0,0,0)',
                paper_bgcolor='rgba(0,0,0,0)'
            )
            st.plotly_chart(fig_category, use_container_width=True)
        else:
            st.info("No alerts to display")

    with col2:
        st.markdown('<div class="section-header">📊 Batch Comparison</div>', unsafe_allow_html=True)
        
        batch_fig = create_batch_comparison(batch_details)
        if batch_fig:
            st.plotly_chart(batch_fig, use_container_width=True)
        else:
            st.info("No batch data available")

    st.markdown("---")

    # Batch Analysis with improved layout
    st.markdown('<div class="section-header">🏫 Detailed Batch Analysis</div>', unsafe_allow_html=True)

    # Filter batches
    if selected_batch == 'All':
        display_batches = batch_details
    else:
        display_batches = {selected_batch: batch_details[selected_batch]}

    if display_batches:
        # Create grid layout
        cols = st.columns(2)
        for i, (batch_name, details) in enumerate(display_batches.items()):
            with cols[i % 2]:
                # Calculate batch health score
                total = details['total_alerts']
                critical_pct = (details['by_severity'].get('RED', 0) / total * 100) if total > 0 else 0
                health_color = "#dc3545" if critical_pct > 50 else "#ffc107" if critical_pct > 25 else "#28a745"
                
                st.markdown(f"""
                <div class="batch-card">
                    <h3 style="color: #667eea; margin-bottom: 1rem;">📚 {batch_name}</h3>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1rem;">
                        <div>
                            <span class="stat-badge" style="background: #e0e7ff; color: #667eea;">
                                Total: {details['total_alerts']}
                            </span>
                        </div>
                        <div>
                            <span class="stat-badge" style="background: #fff3cd; color: #856404;">
                                Start: {details.get('start_date', 'N/A')}
                            </span>
                        </div>
                    </div>
                    <div style="display: flex; gap: 1rem; margin-bottom: 1rem;">
                        <span class="stat-badge" style="background: #fff3cd; color: #856404;">
                            🟡 Warnings: {details['by_severity'].get('YELLOW', 0)}
                        </span>
                        <span class="stat-badge" style="background: #f8d7da; color: #721c24;">
                            🔴 Critical: {details['by_severity'].get('RED', 0)}
                        </span>
                    </div>
                    <div style="background: #f8f9fa; padding: 0.8rem; border-radius: 8px;">
                        <strong style="color: #495057;">Alert Categories:</strong><br>
                        <div style="margin-top: 0.5rem;">
                            {', '.join([f"<span class='stat-badge' style='background: #e9ecef; color: #495057;'>{k}: {v}</span>" for k, v in details['by_category'].items()])}
                        </div>
                    </div>
                    <div style="margin-top: 1rem; padding: 0.8rem; background: {health_color}20; border-radius: 8px; border-left: 4px solid {health_color};">
                        <strong>Health Score:</strong> {100 - critical_pct:.1f}%
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Show recent alerts
                batch_alerts = filtered_alerts[filtered_alerts['details'].apply(
                    lambda x: x.get('batch') == batch_name if isinstance(x, dict) else False
                )]

                if not batch_alerts.empty:
                    with st.expander(f"📋 View Recent Alerts ({len(batch_alerts)} total)", expanded=False):
                        for _, alert in batch_alerts.head(5).iterrows():
                            severity_emoji = "🔴" if alert['severity'] == 'RED' else "🟡"
                            severity_color = "#ffc107" if alert['severity'] == 'YELLOW' else "#dc3545"
                            st.markdown(f"""
                            <div class="alert-item" style="border-left-color: {severity_color};">
                                {severity_emoji} <strong>{alert['category']}</strong><br>
                                {alert['message']}<br>
                                <small style="color: #666;">
                                    📅 {alert['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}
                                </small>
                            </div>
                            """, unsafe_allow_html=True)

    st.markdown("---")

    # Enhanced Alerts Table
    st.markdown('<div class="section-header">📋 Detailed Alert Records</div>', unsafe_allow_html=True)
    
    # Export button
    col1, col2 = st.columns([4, 1])
    with col2:
        if not filtered_alerts.empty:
            csv_data = export_filtered_data(filtered_alerts)
            st.download_button(
                label="📥 Export CSV",
                data=csv_data,
                file_name=f"alerts_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True
            )

    if not filtered_alerts.empty:
        # Prepare display data
        display_df = filtered_alerts.copy()
        display_df['timestamp'] = display_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M:%S')
        display_df['batch'] = display_df['details'].apply(
            lambda x: x.get('batch', 'Unknown') if isinstance(x, dict) else 'Unknown'
        )
        display_df['attendance'] = display_df['details'].apply(
            lambda x: f"{x.get('attendance_percentage', 0)}%" if isinstance(x, dict) else 'N/A'
        )

        # Select and reorder columns
        display_columns = ['timestamp', 'severity', 'category', 'batch', 'attendance', 'message']
        
        st.dataframe(
            display_df[display_columns],
            use_container_width=True,
            height=450,
            column_config={
                "timestamp": st.column_config.TextColumn(
                    "Timestamp",
                    help="When the alert was generated"
                ),
                "severity": st.column_config.SelectboxColumn(
                    "Severity",
                    options=["RED", "YELLOW"],
                    help="Alert severity level"
                ),
                "category": st.column_config.TextColumn(
                    "Category",
                    help="Type of alert"
                ),
                "batch": st.column_config.TextColumn(
                    "Batch",
                    help="Training batch name"
                ),
                "attendance": st.column_config.TextColumn(
                    "Attendance",
                    help="Attendance percentage"
                ),
                "message": st.column_config.TextColumn(
                    "Message",
                    help="Alert description",
                    width="large"
                )
            }
        )
    else:
        st.info("🔍 No alerts match the current filters. Try adjusting your selection.")

    # Footer with enhanced information
    st.markdown("---")
    footer_col1, footer_col2, footer_col3 = st.columns(3)
    
    with footer_col1:
        st.caption(f"🕐 Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    with footer_col2:
        st.caption(f"📊 Total records: {len(data.get('alerts', []))} alerts across {len(batch_details)} batches")
    
    with footer_col3:
        st.caption("💡 Tip: Use filters in sidebar to drill down into specific data")

if __name__ == "__main__":
    main()