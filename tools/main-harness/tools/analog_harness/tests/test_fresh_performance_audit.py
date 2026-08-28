import json
from pathlib import Path

from tools.analog_harness.fresh_performance_audit import (
    AuditInput,
    build_performance_audit,
    write_performance_audit,
)


def _write_state(path: Path, *, design_id: str, closure: str, post_status: str, include_pvt: bool) -> None:
    evidence = [
        {
            "stage": "layout_verification",
            "status": "pass",
            "metrics": {
                "drc_count": 0,
                "lvs_match": "yes",
                "pex_caps": 17,
                "pex_total_cap_ff": 42.5,
            },
            "artifacts": {
                "raw_extracted_netlist_sha256": f"{design_id}-raw-pex-sha",
            },
        },
        {
            "stage": "post_sim",
            "status": post_status,
            "metrics": {
                "dcgain": 71.25,
                "GBW": 4.5e6,
                "phase_margin": 61.0,
                "Power": 0.031,
                "settlingTime": 2.9e-7,
            },
        },
    ]
    if include_pvt:
        evidence.append(
            {
                "stage": "pvt_sim",
                "status": "pass",
                "metrics": {
                    "pvt_passed_corners": 3,
                    "pvt_total_corners": 3,
                    "pvt_min_GBW": 3.8e6,
                    "pvt_max_Power": 0.036,
                },
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "candidate_id": "cand_0001",
                "closure_level": closure,
                "design_id": design_id,
                "performance_feasible": True,
                "evidence": evidence,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def test_audit_counts_real_post_layout_separately_from_proxy(tmp_path: Path) -> None:
    real = tmp_path / "real" / "state.json"
    proxy = tmp_path / "proxy" / "state.json"
    _write_state(real, design_id="smcnr_se_2st_amp", closure="L6_post_layout_pvt", post_status="pass", include_pvt=True)
    _write_state(
        proxy,
        design_id="ramos_pfc_pin_3",
        closure="L4_layout_verified_mos_only",
        post_status="proxy_fallback",
        include_pvt=False,
    )

    report = build_performance_audit(
        [
            AuditInput("smcnr_se_2st_amp", "fixed_gds_reextract", real),
            AuditInput("ramos_pfc_pin_3", "exact_candidate_physical", proxy),
        ]
    )

    assert report["counts"] == {
        "total_records": 2,
        "l6_records": 1,
        "real_post_layout_pass": 1,
        "proxy_post_layout": 1,
        "pvt_pass_3_of_3": 1,
        "layout_drc0_lvs_yes": 2,
    }
    by_design = {record["design_id"]: record for record in report["records"]}
    assert by_design["smcnr_se_2st_amp"]["pex"] == {
        "cap_count": 17,
        "raw_sha256": "smcnr_se_2st_amp-raw-pex-sha",
        "total_cap_ff": 42.5,
    }
    assert by_design["ramos_pfc_pin_3"]["post_layout"]["real_simulation"] is False
    assert by_design["ramos_pfc_pin_3"]["pvt"]["status"] == "missing"


def test_write_performance_audit_emits_json_and_markdown(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    _write_state(state, design_id="leung_dfcfc1_pin_3", closure="L6_post_layout_pvt", post_status="pass", include_pvt=True)
    report = build_performance_audit([AuditInput("leung_dfcfc1_pin_3", "exact_candidate_physical", state)])

    written = write_performance_audit(report, tmp_path / "out", stem="fresh_performance_audit")

    assert written["json"].is_file()
    assert written["markdown"].is_file()
    assert json.loads(written["json"].read_text(encoding="utf-8"))["counts"]["total_records"] == 1
    markdown = written["markdown"].read_text(encoding="utf-8")
    assert "leung_dfcfc1_pin_3" in markdown
    assert "real" in markdown
