package legionforge.authz

default allow = false

default capability_allow = false

capability_allow if {
  input.enclave_id == "core"
  input.capability in {"TRADE_EXECUTE", "MARKET_DATA", "TELEMETRY_WRITE", "CONSENSUS"}
}

capability_allow if {
  input.enclave_id == "tax"
  input.capability in {"TAX_SIMULATE", "TAX_REPORT", "TELEMETRY_WRITE"}
}

capability_allow if {
  input.enclave_id == "procurement"
  input.capability in {"PROCURE_HARDWARE", "MAILBOX_FORWARD", "TELEMETRY_WRITE"}
}

denied_reasons contains reason if {
  not input.attested
  reason := "runtime attestation missing"
}

denied_reasons contains reason if {
  input.consensus_votes < input.min_consensus
  reason := "insufficient verifier consensus"
}

denied_reasons contains reason if {
  input.execution_mode == "live"
  not input.live_trading_enabled
  reason := "live trading disabled"
}

denied_reasons contains reason if {
  input.execution_mode == "live"
  not input.physical_key_authenticated
  reason := "physical key auth required for live path"
}

denied_reasons contains reason if {
  not capability_allow
  reason := "capability denied for enclave"
}

allow if {
  count(denied_reasons) == 0
}
