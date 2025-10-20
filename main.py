import streamlit as st
import serial
import pandas as pd
import re
import datetime
import time

# --- Page Configuration ---
st.set_page_config(
    page_title="LoRa Sensor Dashboard",
    page_icon="🩺",
    layout="wide"
)

# --- Session State Initialization ---
# This dictionary holds our application's state
if 'ser' not in st.session_state:
    st.session_state.ser = None  # Holds the serial connection object
if 'data' not in st.session_state:
    # DataFrame to store all historical data
    st.session_state.data = pd.DataFrame(columns=["Time", "BPM", "IR Value", "RSSI"])
if 'running' not in st.session_state:
    st.session_state.running = False

# --- Serial Data Parsing Function ---
def parse_serial_line(line):
    """
    Parses the specific line format from your receiver.ino:
    "Received packet: 'BPM,IR_VALUE' with RSSI -XX"
    """
    # Regex to find: 'data_payload' and rssi_value
    match = re.search(r"Received packet: '([^']*)' with RSSI (.*)", line)
    
    if not match:
        return None, None, None, None

    data_payload = match.group(1)  # This will be "BPM,IR_VALUE"
    rssi_val_str = match.group(2)    # This will be the RSSI value as a string

    try:
        # Parse the data payload
        parts = data_payload.split(',')
        if len(parts) == 2:
            bpm_val = float(parts[0])
            ir_val = float(parts[1])
            rssi_val = float(rssi_val_str)
            timestamp = datetime.datetime.now()
            
            return timestamp, bpm_val, ir_val, rssi_val
    except Exception as e:
        st.warning(f"Could not parse data payload: '{data_payload}'. Error: {e}")
        
    return None, None, None, None

# --- Main Application UI ---
st.title("🩺 LoRa Heart Rate & SpO2 Dashboard")
st.markdown("Visualizing real-time data from the `receiver.ino` code.")

# --- Sidebar for Connection ---
st.sidebar.header("Connection Settings")
port = st.sidebar.text_input("Serial Port", help="E.g., COM3 (Windows) or /dev/ttyUSB0 (Linux)")
# The baud rate is set to 9600 in your receiver.ino [cite: 1]
baud_rate = 9600 

if st.sidebar.button("Connect", key="connect"):
    if not port:
        st.sidebar.error("Please enter a serial port.")
    else:
        try:
            # Connect to the serial port
            st.session_state.ser = serial.Serial(port, baud_rate, timeout=1)
            st.session_state.running = True
            st.sidebar.success(f"Connected to {port} at {baud_rate} baud.")
        except serial.SerialException as e:
            st.sidebar.error(f"Failed to connect: {e}")
            st.session_state.running = False

if st.sidebar.button("Disconnect", key="disconnect"):
    if st.session_state.ser and st.session_state.ser.is_open:
        st.session_state.ser.close()
    st.session_state.running = False
    st.session_state.ser = None
    st.sidebar.info("Disconnected from serial port.")

# --- Main Dashboard Area ---
st.header("Live Data Metrics")
col1, col2, col3 = st.columns(3)
bpm_metric = col1.empty()
ir_metric = col2.empty()
rssi_metric = col3.empty()

st.header("Data Charts")
chart_placeholder = st.empty()

# --- Real-time Data Loop ---
if not st.session_state.running:
    st.info("Please connect to a serial port from the sidebar to start receiving data.")
    # Set default "N/A" values
    bpm_metric.metric("Heart Rate (BPM)", "N/A")
    ir_metric.metric("Raw IR Value", "N/A")
    rssi_metric.metric("Signal Strength (RSSI)", "N/A")

while st.session_state.running:
    if st.session_state.ser and st.session_state.ser.is_open:
        try:
            # Read one line from the serial port
            line = st.session_state.ser.readline().decode('utf-8').strip()

            if line:
                # Try to parse the line
                timestamp, bpm, ir, rssi = parse_serial_line(line)
                
                if timestamp:
                    # --- 1. Update DataFrame ---
                    new_data = pd.DataFrame({
                        "Time": [timestamp],
                        "BPM": [bpm],
                        "IR Value": [ir],
                        "RSSI": [rssi]
                    })
                    st.session_state.data = pd.concat([st.session_state.data, new_data], ignore_index=True)
                    
                    # Keep only the last 200 data points for performance
                    st.session_state.data = st.session_state.data.tail(200)

                    # --- 2. Update Metrics ---
                    # Filter out the '0' BPM values for a more stable "last valid" metric
                    last_valid_bpm = st.session_state.data[st.session_state.data["BPM"] > 0]["BPM"].iloc[-1] if not st.session_state.data[st.session_state.data["BPM"] > 0].empty else 0
                    
                    bpm_metric.metric("Heart Rate (BPM)", f"{last_valid_bpm:.1f}")
                    ir_metric.metric("Raw IR Value", f"{ir:.0f}")
                    rssi_metric.metric("Signal Strength (RSSI)", f"{rssi:.0f} dBm")

                    # --- 3. Update Charts ---
                    chart_df = st.session_state.data.set_index("Time")
                    
                    with chart_placeholder.container():
                        st.subheader("Heart Rate (BPM)")
                        st.line_chart(chart_df["BPM"])
                        
                        st.subheader("Raw IR Value")
                        st.line_chart(chart_df["IR Value"])
                        
                        st.subheader("Signal Strength (RSSI)")
                        st.line_chart(chart_df["RSSI"])

            # A short delay to allow the Streamlit app to breathe
            time.sleep(0.01)

        except serial.SerialException:
            st.error("Serial connection lost. Please reconnect.")
            st.session_state.running = False
            st.session_state.ser = None
        except Exception as e:
            st.warning(f"An error occurred: {e}")
            time.sleep(0.5)
    else:
        st.session_state.running = False
        st.info("Connection lost or not established.")