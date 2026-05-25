import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime
import time
from d365_bot import run_d365_automation

# --- CONFIGURATION ---
AUTO_LOGIN_EMAIL = "tcexp01@dc.libgroup.com"
AUTO_LOGIN_PASSWORD = "Tc&Exp0#1385!"

# --- SQLITE DATABASE FUNCTIONS ---
def init_db():
    conn = sqlite3.connect("uploads.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS upload_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT,
            sheet_name TEXT,
            upload_time TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def log_file_and_save_data(file_name, sheet_name, df):
    conn = sqlite3.connect("uploads.db")
    cursor = conn.cursor()
    upload_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO upload_history (file_name, sheet_name, upload_time) VALUES (?, ?, ?)", 
                   (file_name, sheet_name, upload_time))
    upload_id = cursor.lastrowid 
    
    df_to_save = df.copy()
    df_to_save['upload_id'] = upload_id
    df_to_save.to_sql('shipment_data', conn, if_exists='append', index=False)
    conn.commit()
    conn.close()

def get_upload_history():
    conn = sqlite3.connect("uploads.db")
    df = pd.read_sql_query("SELECT id, file_name, sheet_name, upload_time FROM upload_history ORDER BY id DESC", conn)
    conn.close()
    return df

def get_historical_data(upload_id):
    conn = sqlite3.connect("uploads.db")
    df = pd.read_sql_query(f"SELECT * FROM shipment_data WHERE upload_id = {upload_id}", conn)
    if 'upload_id' in df.columns:
        df = df.drop(columns=['upload_id'])
    conn.close()
    return df

def delete_upload_records(upload_ids):
    if not upload_ids: return
    conn = sqlite3.connect("uploads.db")
    cursor = conn.cursor()
    placeholders = ','.join(['?'] * len(upload_ids))
    cursor.execute(f"DELETE FROM upload_history WHERE id IN ({placeholders})", upload_ids)
    cursor.execute(f"DELETE FROM shipment_data WHERE upload_id IN ({placeholders})", upload_ids)
    conn.commit()
    conn.close()

# --- REUSABLE COMPONENT FOR METRICS ---
def display_data_dashboard(df):
    st.markdown("### Data Summary")
    col1, col2, col3, col4 = st.columns(4)
    with col1: st.metric(label="Total Rows", value=len(df))
    with col2: st.metric(label="Unique INV NO", value=df['INV NO'].nunique() if 'INV NO' in df.columns else 0)
    with col3: st.metric(label="Unique Reg", value=df['Reg'].nunique() if 'Reg' in df.columns else 0)
    with col4: st.metric(label="Unique Style", value=df['Style'].nunique() if 'Style' in df.columns else 0)

# --- STREAMLIT UI ---
def main():
    st.set_page_config(page_title="D365 Invoice Automation", page_icon="📊", layout="wide")
    init_db()
    st.title("D365 Invoice Bulk Export")
    
    tab1, tab2 = st.tabs(["🚀 New Upload & Automation", "🗂️ Historical Data Viewer"])

    with tab1:
        uploaded_file = st.file_uploader("Upload Excel/CSV File", type=["xlsx", "xls", "xlsb", "csv"])

        if uploaded_file is not None:
            try:
                # Load Data
                if uploaded_file.name.endswith('.csv'):
                    df = pd.read_csv(uploaded_file, dtype=str)
                else:
                    engine = 'pyxlsb' if uploaded_file.name.endswith('.xlsb') else None
                    df = pd.read_excel(uploaded_file, engine=engine, dtype=str)
                
                df.columns = df.columns.astype(str).str.strip()
                df = df.fillna('')
                df = df.astype(str)
                
                def join_strings(x):
                    # Filter out empty/null strings and join
                    return ','.join([str(i).strip().zfill(10) for i in x if str(i).strip() and str(i).lower() != 'nan'])
                
                # Pre-processing
                numeric_cols = ['CTNS', 'NW/KGS', 'GW/KGS', 'CMB']
                for col in numeric_cols:
                    if col in df.columns:
                        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

                # --- GROUPING LOGIC ---
                agg_rules = {
                    'ORDERNO': join_strings,
                    'CTNS': 'sum',
                    'NW/KGS': 'sum',
                    'GW/KGS': 'sum',
                    'CMB': 'sum',
                    'PODD': 'first',
                    'LEAVEFTY': 'first',
                    'CTMNO': 'first',
                    'DESTINATION': 'first',
                    'FWD-WH': 'first',
                    'Reg': 'first'
                }
                
                # Create a version for storage vs processing
                processed_df = df.groupby('INV NO', as_index=False).agg(agg_rules)
                processed_df['ORDERNO'] = processed_df['ORDERNO'].apply(lambda x: ','.join([i.zfill(10) for i in x.split(',')]))
                processed_df['INV NO'] = processed_df['INV NO'].astype(str)
                processed_df['CTMNO'] = processed_df['CTMNO'].astype(str)
                processed_df.insert(0, 'Status', 'Pending ⏳')
                st.session_state.processed_df = processed_df
                
                id_columns = ['INV NO', 'ORDERNO', 'CTMNO']
                for col in id_columns:
                    if col in st.session_state.processed_df.columns:
                        st.session_state.processed_df[col] = st.session_state.processed_df[col].astype(str)
                        
                display_data_dashboard(st.session_state.processed_df)
                table_placeholder = st.empty()
                table_placeholder.dataframe(st.session_state.processed_df, width='stretch')
                
            except Exception as e:
                st.error(f"Error: {e}")

        # --- AUTOMATION LAUNCH ---
        if st.button("Launch Automation", type="primary"):
            if 'processed_df' in st.session_state:
                from selenium import webdriver
                from selenium.webdriver.chrome.options import Options
                
                st.info("🚀 Launching Headless Chrome Browser for Cloud...")
                
                # ==========================================
                # 1. OPEN CHROME ONCE (OUTSIDE THE LOOP)
                # ==========================================
                chrome_options = Options()
                chrome_options.add_argument('--ignore-certificate-errors')
                chrome_options.add_argument('--ignore-ssl-errors')
                
                # 🚨 REQUIRED FOR CLOUD HOSTING 🚨
                chrome_options.add_argument('--headless=new') # Runs invisibly
                chrome_options.add_argument('--no-sandbox') # Bypasses OS security model
                chrome_options.add_argument('--disable-dev-shm-usage') # Overcomes limited RAM on cloud servers
                chrome_options.add_argument('--window-size=1920,1080') # Forces a standard screen size
                
                # Create the single driver instance
                driver = webdriver.Chrome(options=chrome_options)
                print("✅ APP.PY OPENED MAIN BROWSER (HEADLESS)")
                
                # ==========================================
                # 2. START THE LOOP
                # ==========================================
                for i, row in enumerate(st.session_state.processed_df.iterrows()):
                    idx = row[0]
                    data = row[1]
                    
                    invoice_no = str(data['INV NO']).strip()
                    if not invoice_no or invoice_no.lower() == 'nan': 
                        continue
                    
                    # Update status to Processing BEFORE the bot starts
                    st.session_state.processed_df.at[idx, 'Status'] = "Processing ⚙️"
                    table_placeholder.dataframe(st.session_state.processed_df, width='stretch')
                    
                    st.write(f"🚀 Processing Row {i+1}: {invoice_no}")
                    
                    # Run the bot, passing the single driver
                    success, message = run_d365_automation(
                        driver=driver,
                        invoice_no=invoice_no,
                        order_no=str(data['ORDERNO']),
                        podd_date=str(data['PODD']),
                        leavefty_date=str(data['LEAVEFTY']),
                        ctmno=str(data['CTMNO']),
                        destination=str(data['DESTINATION']),
                        forwarder=str(data['FWD-WH']),
                        region=str(data['Reg']),
                        ctns=int(data['CTNS']),
                        nw=round(float(data['NW/KGS']), 2),
                        gw=round(float(data['GW/KGS']), 2),
                        cbm=round(float(data['CMB']), 3),
                        email=AUTO_LOGIN_EMAIL,
                        password=AUTO_LOGIN_PASSWORD
                    )
                    
                    # Update status to Complete/Fail AFTER bot finishes
                    if success: 
                        st.session_state.processed_df.at[idx, 'Status'] = "Complete ✅"
                        st.success(f"Invoice {invoice_no}: {message}")
                    else: 
                        st.session_state.processed_df.at[idx, 'Status'] = "Fails ❌"
                        st.error(f"Invoice {invoice_no}: {message}")
                        
                    # Refresh table to show final status
                    table_placeholder.dataframe(st.session_state.processed_df, width='stretch')
                    
                st.success("🎉 Batch Processing Finished! All rows executed in one browser window.")              

    with tab2:
        st.header("🗂️ Historical Data Viewer")
        
        # Use your existing get_upload_history() function
        history_df = get_upload_history()
        
        if not history_df.empty:
            st.dataframe(history_df, width='stretch')
            
            # Allow user to select a past upload to view
            selected_id = st.selectbox("Select Upload ID to view details:", history_df['id'])
            if selected_id:
                historical_data = get_historical_data(selected_id)
                st.dataframe(historical_data, width='stretch')
                
            # Delete history
            if st.button("Delete Selected History", type="secondary"):
                delete_upload_records([selected_id])
                st.rerun() # Refresh the page
        else:
            st.info("No history found yet. Upload a file in the first tab to start saving history!")

if __name__ == "__main__":
    main()