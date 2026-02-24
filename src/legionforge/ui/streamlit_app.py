from __future__ import annotations

import json
import os

import requests
import streamlit as st


st.set_page_config(page_title="LegionForge Truman Dashboard", layout="wide")
st.title("LegionForge: Read-Only Attested Telemetry")

api_url = os.environ.get("LEGIONFORGE_DASHBOARD_API", "http://app:9001")
attestation = st.text_area("Attestation Bundle (JSON)", value="")
if st.button("Fetch Telemetry"):
    headers = {"x-attestation": attestation}
    response = requests.get(f"{api_url}/telemetry", headers=headers, timeout=5)
    if response.ok:
        st.json(response.json())
    else:
        st.error(f"Failed ({response.status_code}): {response.text}")

if st.button("Fetch Daily Update"):
    headers = {"x-attestation": attestation}
    response = requests.get(f"{api_url}/daily-update", headers=headers, timeout=5)
    if response.ok:
        st.subheader("Daily Attested Update")
        st.json(response.json())
    else:
        st.error(f"Daily update failed ({response.status_code}): {response.text}")

if st.button("Fetch Obsidian Export Info"):
    headers = {"x-attestation": attestation}
    response = requests.get(f"{api_url}/obsidian-export-info", headers=headers, timeout=5)
    if response.ok:
        st.subheader("Obsidian Export")
        st.json(response.json())
    else:
        st.error(f"Obsidian info failed ({response.status_code}): {response.text}")

st.caption(
    "Dashboard exposes attested high-level telemetry only: PnL/equity, position map, evolution log, and obsidian export metadata."
)
