import struct
import pandas as pd
import streamlit as st
from pymodbus.client import ModbusTcpClient

"""Streamlit-based Modbus TCP tag loader and live reader."""


# ---------------------------------------------------------
# Helper functions
# ---------------------------------------------------------

def connect_modbus(host, port, timeout):
    """
    Create and connect a Modbus TCP client.
    """
    client = ModbusTcpClient(host=host, port=port, timeout=timeout)
    connected = client.connect()
    return client, connected


def read_registers(client, register_type, address, count, slave_id):
    """
    Read Modbus registers based on selected register type.
    """
    if register_type == "Holding Register":
        result = client.read_holding_registers(address=address, count=count, device_id=slave_id)
    elif register_type == "Input Register":
        result = client.read_input_registers(address=address, count=count, device_id=slave_id)
    else:
        raise ValueError("Unsupported register type")

    if result.isError():
        raise RuntimeError(f"Modbus error: {result}")

    return result.registers


def read_bits(client, bit_type, address, count, slave_id):
    """
    Read Modbus coils or discrete inputs.
    """
    if bit_type == "Coil":
        result = client.read_coils(address=address, count=count, device_id=slave_id)
    elif bit_type == "Discrete Input":
        result = client.read_discrete_inputs(address=address, count=count, device_id=slave_id)
    else:
        raise ValueError("Unsupported bit type")

    if result.isError():
        raise RuntimeError(f"Modbus error: {result}")

    return result.bits[:count]


def decode_registers(registers, data_type, word_order="ABCD"):
    """
    Decode one or more 16-bit Modbus registers into useful values.

    Supported data types:
    - UINT16
    - INT16
    - UINT32
    - INT32
    - FLOAT32
    - BOOL_FROM_REGISTER
    """

    if data_type == "UINT16":
        return registers[0]

    if data_type == "INT16":
        value = registers[0]
        if value >= 32768:
            value -= 65536
        return value

    if data_type in ["UINT32", "INT32", "FLOAT32"]:
        if len(registers) < 2:
            raise ValueError(f"{data_type} requires 2 registers")

        reg1, reg2 = registers[0], registers[1]

        if word_order == "CDAB":
            reg1, reg2 = reg2, reg1

        raw = struct.pack(">HH", reg1, reg2)

        if data_type == "UINT32":
            return struct.unpack(">I", raw)[0]

        if data_type == "INT32":
            return struct.unpack(">i", raw)[0]

        if data_type == "FLOAT32":
            return struct.unpack(">f", raw)[0]

    if data_type == "BOOL_FROM_REGISTER":
        return registers[0]

    if data_type == "BOOL":
        return bool(registers[0])

    raise ValueError(f"Unsupported data type: {data_type}")


def extract_bit(register_value, bit_number):
    """
    Extract one bit from a 16-bit register value.
    """
    if bit_number is None:
        return None

    bit_number = int(bit_number)

    if bit_number < 0 or bit_number > 15:
        raise ValueError("Bit number must be between 0 and 15")

    return bool((int(register_value) >> bit_number) & 1)


def required_register_count(data_type):
    """
    Return how many Modbus registers are required for the selected data type.
    """
    if data_type in ["UINT16", "INT16", "BOOL_FROM_REGISTER", "BOOL"]:
        return 1

    if data_type in ["UINT32", "INT32", "FLOAT32"]:
        return 2

    return 1


def default_tag_dataframe():
    """
    Default tag list shown in Streamlit.
    """
    return pd.DataFrame(
        [
            {
                "Tag Name": "Temperature_1",
                "Sensor Name": "Temperature Sensor",
                "Register Type": "Holding Register",
                "Address": 0,
                "Data Type": "FLOAT32",
                "Multiplier": 0.1,
                "Unit": "degC",
                "Bit": "",
                "Word Order": "ABCD",
                "Slave ID": 1,
                "Enabled": True,
            },
            {
                "Tag Name": "Pump_Run_Status",
                "Sensor Name": "Pump Status",
                "Register Type": "Holding Register",
                "Address": 10,
                "Data Type": "BOOL_FROM_REGISTER",
                "Multiplier": 1,
                "Unit": "bool",
                "Bit": 0,
                "Word Order": "ABCD",
                "Slave ID": 1,
                "Enabled": True,
            },
        ]
    )


def validate_tag_table(df):
    """
    Basic validation for tag configuration.
    """
    required_columns = [
        "Tag Name",
        "Sensor Name",
        "Register Type",
        "Address",
        "Data Type",
        "Multiplier",
        "Unit",
        "Bit",
        "Word Order",
        "Slave ID",
        "Enabled",
    ]

    missing = [col for col in required_columns if col not in df.columns]

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    return True


# ---------------------------------------------------------
# Streamlit page
# ---------------------------------------------------------

st.set_page_config(
    page_title="Modbus TCP Tag Loader",
    page_icon="🔌",
    layout="wide",
)

st.title("Modbus TCP Tag Loader")
st.caption("Connect to a Modbus TCP application/device and map registers to tags.")

if "modbus_client" not in st.session_state:
    st.session_state.modbus_client = None
if "modbus_connected" not in st.session_state:
    st.session_state.modbus_connected = False
if "connected_host" not in st.session_state:
    st.session_state.connected_host = None
if "connected_port" not in st.session_state:
    st.session_state.connected_port = None

# ---------------------------------------------------------
# Sidebar connection settings
# ---------------------------------------------------------

st.sidebar.header("Connection Settings")

host = st.sidebar.text_input("Modbus TCP Host/IP", value="192.168.1.2")
port = st.sidebar.number_input("Port", min_value=1, max_value=65535, value=502)
timeout = st.sidebar.number_input("Timeout Seconds", min_value=1, max_value=30, value=3)
default_slave = st.sidebar.number_input("Default Slave ID", min_value=1, max_value=247, value=1)

st.sidebar.info("Common Modbus TCP port is 502, but your application may use another port.")

connect_button = st.sidebar.button("Connect")
disconnect_button = st.sidebar.button("Disconnect")

if connect_button:
    previous_client = st.session_state.modbus_client
    if previous_client is not None:
        previous_client.close()

    client, connected = connect_modbus(host, int(port), int(timeout))

    if connected:
        st.session_state.modbus_client = client
        st.session_state.modbus_connected = True
        st.session_state.connected_host = host
        st.session_state.connected_port = int(port)
        st.sidebar.success(f"Connected to {host}:{port}")
    else:
        st.session_state.modbus_client = None
        st.session_state.modbus_connected = False
        st.session_state.connected_host = None
        st.session_state.connected_port = None
        st.sidebar.error(f"Could not connect to {host}:{port}")

if disconnect_button:
    if st.session_state.modbus_client is not None:
        st.session_state.modbus_client.close()
    st.session_state.modbus_client = None
    st.session_state.modbus_connected = False
    st.session_state.connected_host = None
    st.session_state.connected_port = None
    st.sidebar.info("Connection closed.")

if st.session_state.modbus_connected:
    st.sidebar.success(
        f"Active connection: {st.session_state.connected_host}:{st.session_state.connected_port}"
    )
else:
    st.sidebar.warning("Not connected. Click Connect to hold a Modbus session.")

# ---------------------------------------------------------
# Tag configuration
# ---------------------------------------------------------

st.header("Tag/Register Configuration")

st.write(
    "Upload a CSV file or edit the table below. Each row becomes a tag mapped to a Modbus register."
)

uploaded_file = st.file_uploader("Upload tag configuration CSV", type=["csv"])

if uploaded_file is not None:
    tag_df = pd.read_csv(uploaded_file)
else:
    tag_df = default_tag_dataframe()

try:
    validate_tag_table(tag_df)
except Exception as e:
    st.error(str(e))
    st.stop()

edited_df = st.data_editor(
    tag_df,
    num_rows="dynamic",
    width="stretch",
    column_config={
        "Tag Name": st.column_config.TextColumn("Tag Name", required=True),
        "Sensor Name": st.column_config.TextColumn("Sensor Name"),
        "Register Type": st.column_config.SelectboxColumn(
            "Register Type",
            options=[
                "Holding Register",
                "Input Register",
                "Coil",
                "Discrete Input",
            ],
            required=True,
        ),
        "Address": st.column_config.NumberColumn("Address", min_value=0, step=1, required=True),
        "Data Type": st.column_config.SelectboxColumn(
            "Data Type",
            options=[
                "UINT16",
                "INT16",
                "UINT32",
                "INT32",
                "FLOAT32",
                "BOOL_FROM_REGISTER",
                "BOOL",
            ],
            required=True,
        ),
        # Use table data or fallback logic in code for defaults.
        "Multiplier": st.column_config.NumberColumn("Multiplier"),
        "Unit": st.column_config.TextColumn("Unit"),
        "Bit": st.column_config.TextColumn("Bit"),
        "Word Order": st.column_config.SelectboxColumn(
            "Word Order",
            options=["ABCD", "CDAB"],
        ),
        "Slave ID": st.column_config.NumberColumn(
            "Slave ID",
            min_value=1,
            max_value=247,
            step=1,
            default=default_slave,
        ),
        "Enabled": st.column_config.CheckboxColumn("Enabled"),
    },
)

# ---------------------------------------------------------
# CSV template download
# ---------------------------------------------------------

csv_template = default_tag_dataframe().to_csv(index=False).encode("utf-8")

st.download_button(
    label="Download CSV Template",
    data=csv_template,
    file_name="modbus_tag_template.csv",
    mime="text/csv",
)

# ---------------------------------------------------------
# Read Modbus values
# ---------------------------------------------------------

st.header("Read Values")

read_button = st.button("Read Tags", type="primary")

if read_button:
    if not st.session_state.modbus_connected or st.session_state.modbus_client is None:
        st.error("No active Modbus connection. Use Connect in the sidebar first.")
    else:
        client = st.session_state.modbus_client
        if not client.connect():
            st.session_state.modbus_connected = False
            st.session_state.modbus_client = None
            st.session_state.connected_host = None
            st.session_state.connected_port = None
            st.error("Connection lost. Please connect again.")
            st.stop()

        try:
            st.success(
                f"Reading from {st.session_state.connected_host}:{st.session_state.connected_port}"
            )

            results = []

            enabled_df = edited_df[edited_df["Enabled"] == True]

            for _, row in enabled_df.iterrows():
                tag_name = str(row["Tag Name"])
                sensor_name = str(row["Sensor Name"])
                register_type = str(row["Register Type"])
                address = int(row["Address"])
                data_type = str(row["Data Type"])
                multiplier = float(row["Multiplier"]) if pd.notna(row["Multiplier"]) else 1.0
                unit = str(row["Unit"]) if pd.notna(row["Unit"]) else ""
                word_order = str(row["Word Order"]) if pd.notna(row["Word Order"]) else "ABCD"
                slave_id = int(row["Slave ID"]) if pd.notna(row["Slave ID"]) else int(default_slave)

                bit_value = None
                raw_value = None
                scaled_value = None
                status = "OK"

                try:
                    if register_type in ["Coil", "Discrete Input"]:
                        bits = read_bits(
                            client=client,
                            bit_type=register_type,
                            address=address,
                            count=1,
                            slave_id=slave_id,
                        )

                        raw_value = bool(bits[0])
                        scaled_value = raw_value

                    else:
                        count = required_register_count(data_type)

                        registers = read_registers(
                            client=client,
                            register_type=register_type,
                            address=address,
                            count=count,
                            slave_id=slave_id,
                        )

                        decoded_value = decode_registers(
                            registers=registers,
                            data_type=data_type,
                            word_order=word_order,
                        )

                        raw_value = decoded_value

                        if data_type == "BOOL_FROM_REGISTER":
                            bit = row["Bit"]

                            if bit == "" or pd.isna(bit):
                                bit_value = None
                                scaled_value = decoded_value
                            else:
                                bit_value = extract_bit(decoded_value, int(bit))
                                scaled_value = bit_value
                        else:
                            scaled_value = decoded_value * multiplier

                    results.append(
                        {
                            "Tag Name": tag_name,
                            "Sensor Name": sensor_name,
                            "Register Type": register_type,
                            "Address": address,
                            "Data Type": data_type,
                            "Raw Value": raw_value,
                            "Scaled Value": scaled_value,
                            "Multiplier": multiplier,
                            "Unit": unit,
                            "Bit": row["Bit"],
                            "Slave ID": slave_id,
                            "Status": status,
                        }
                    )

                except Exception as tag_error:
                    results.append(
                        {
                            "Tag Name": tag_name,
                            "Sensor Name": sensor_name,
                            "Register Type": register_type,
                            "Address": address,
                            "Data Type": data_type,
                            "Raw Value": None,
                            "Scaled Value": None,
                            "Multiplier": multiplier,
                            "Unit": unit,
                            "Bit": row["Bit"],
                            "Slave ID": slave_id,
                            "Status": f"ERROR: {tag_error}",
                        }
                    )

            results_df = pd.DataFrame(results)

            st.subheader("Tag Values")
            st.dataframe(results_df, width="stretch")

            output_csv = results_df.to_csv(index=False).encode("utf-8")

            st.download_button(
                label="Download Read Results",
                data=output_csv,
                file_name="modbus_tag_read_results.csv",
                mime="text/csv",
            )

        except Exception as e:
            st.error(f"Application error: {e}")


# ---------------------------------------------------------
# Help section
# ---------------------------------------------------------

with st.expander("CSV Format Help"):
    st.markdown(
        """
Required columns:

- **Tag Name**: Name assigned to the value in your application.
- **Sensor Name**: Friendly sensor description.
- **Register Type**: Holding Register, Input Register, Coil, or Discrete Input.
- **Address**: Modbus address, usually zero-based.
- **Data Type**: UINT16, INT16, UINT32, INT32, FLOAT32, BOOL_FROM_REGISTER, or BOOL.
- **Multiplier**: Scaling factor applied to numeric values.
- **Unit**: Engineering unit, for example degC, bar, %, V, A.
- **Bit**: Bit number from 0 to 15 when extracting a status bit from a register.
- **Word Order**: ABCD or CDAB for 32-bit values.
- **Slave ID**: Modbus unit ID.
- **Enabled**: True or False.
"""
    )