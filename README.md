# Modbus Tag Loader (Streamlit)

This project provides a simple Streamlit interface for:

- configuring Modbus TCP tag mappings,
- reading values from Holding/Input Registers, Coils, and Discrete Inputs,
- scaling and decoding values,
- downloading read results as CSV.

## File Overview

- `Modbus_tag_loader.py`: Main Streamlit app and Modbus read logic.

## Requirements

- Python 3.10+ (tested on Python 3.13)
- Packages:
  - `streamlit`
  - `pandas`
  - `pymodbus`

Install dependencies:

```powershell
pip install streamlit pandas pymodbus
```

## How To Run

This is a Streamlit app, so run it with Streamlit (not plain `python`):

```powershell
streamlit run Modbus_tag_loader.py
```

If Streamlit is not on PATH:

```powershell
python -m streamlit run Modbus_tag_loader.py
```

## UI Workflow

1. Set Modbus connection settings in the sidebar:
  - Host/IP (default: `192.168.1.2`)
  - Port (default: `502`)
   - Timeout
   - Default Slave ID
2. Click **Connect** to establish and hold the Modbus TCP session.
3. Upload a CSV tag list or use/edit the default table.
4. Click **Read Tags** to poll values from the active connection.
5. Review results and download CSV output.

## CSV Columns

Required columns in uploaded CSV:

- `Tag Name`
- `Sensor Name`
- `Register Type` (`Holding Register`, `Input Register`, `Coil`, `Discrete Input`)
- `Address`
- `Data Type` (`UINT16`, `INT16`, `UINT32`, `INT32`, `FLOAT32`, `BOOL_FROM_REGISTER`, `BOOL`)
- `Multiplier`
- `Unit`
- `Bit` (0-15 when extracting from `BOOL_FROM_REGISTER`)
- `Word Order` (`ABCD` or `CDAB` for 32-bit values)
- `Slave ID`
- `Enabled` (`True`/`False`)

## Data Type and Decode Notes

- `UINT16` / `INT16`: 1 register
- `UINT32` / `INT32` / `FLOAT32`: 2 registers, with selectable word order
- `BOOL_FROM_REGISTER`: keeps raw register value and optionally extracts one bit
- `BOOL`: interpreted as `bool(register_value)` for register reads
- For `Coil` and `Discrete Input`, the read value is already boolean.

## Code Adjustments Made

The following adjustments were applied to improve compatibility and consistency:

1. Removed unsupported Streamlit argument:
   - Replaced `st.column_config.NumberColumn("Multiplier", value=1.0)`
   - With `st.column_config.NumberColumn("Multiplier")`
   - Reason: newer/installed Streamlit version raised:
     `TypeError: NumberColumn() got an unexpected keyword argument 'value'`

2. Added support for `BOOL` in register decode path:
   - `decode_registers` now handles `BOOL`
   - `required_register_count` includes `BOOL` as a 1-register type
   - Reason: `BOOL` existed in UI options but was not fully supported for register-based rows.

3. Added persistent connection controls:
  - Sidebar now provides **Connect** and **Disconnect** buttons
  - Connection is stored in Streamlit session state and reused by **Read Tags**
  - Default connection target is now `192.168.1.2:502`
  - Reason: support a held connection instead of opening/closing per read.

## Troubleshooting

- Warning: "missing ScriptRunContext" appears when running with plain `python`.
  - Fix: run with `streamlit run Modbus_tag_loader.py`.
- Connection issues:
  - Verify IP/hostname, port, Slave ID, and firewall access.
- Bad decoded values:
  - Check `Data Type` and `Word Order` (`ABCD` vs `CDAB`).
- Bit extraction errors:
  - Ensure `Bit` is an integer between 0 and 15.

## Notes

- Register address interpretation (zero-based vs one-based) depends on your device documentation.
- The app holds the Modbus client connection until you click **Disconnect** or reload the app.
