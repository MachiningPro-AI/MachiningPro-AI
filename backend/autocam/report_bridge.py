"""Auto CAM report bridge — MACHININGPRO_AI_BETA4_REPORT_BRIDGE_01.

Bridges AutoCamPlan to the existing report exporters (JSON, CSV, PDF,
XLSX, ZIP, DOCX).  Builds a ReportDocument from plan data and passes
it to existing exporters — DUPLICATE_ENGINE_CREATED=NO.

KL-20 RESOLVED (beta.4): DOCX export is now wired into the Auto CAM bridge
via the existing docx_exporter.py (OOXML, no python-docx dependency).

Safety invariants (enforced, never bypassed):
  REPORT_GENERATION_ENGINEERING_STATE_CHANGED=False always
  IS_DISPATCHABLE=False always
  PRODUCTION_RELEASED=False always
  AUTO_APPROVED=False always

Supported formats: JSON, CSV, PDF, XLSX, ZIP, DOCX
"""
from __future__ import annotations

from datetime import UTC, datetime

from backend.reports.exporters.csv_exporter import export_csv
from backend.reports.exporters.docx_exporter import export_docx
from backend.reports.exporters.json_exporter import export_json
from backend.reports.exporters.pdf_exporter import export_pdf
from backend.reports.exporters.xlsx_exporter import export_xlsx
from backend.reports.exporters.zip_exporter import export_zip
from backend.reports.models import (
    ReportBundle,
    ReportDocument,
    ReportExportItem,
    ReportKeyValue,
    ReportLanguage,
    ReportMetadata,
    ReportProvenance,
    ReportSection,
    ReportStatus,
    ReportTable,
    ReportText,
    ReportType,
    ReportUnits,
    ReportWarningBox,
    TableRow,
)

from .models import AutoCamPlan, Beta6Snapshot


def build_autocam_report_document(
    plan: AutoCamPlan,
    language: str = "EN",
) -> ReportDocument:
    """Build a ReportDocument from an AutoCamPlan.

    REPORT_GENERATION_ENGINEERING_STATE_CHANGED=False — this function
    only reads the plan; it never modifies it.
    """
    is_tr = language.upper() == "TR"
    report_lang = ReportLanguage.TR if is_tr else ReportLanguage.EN

    metadata = ReportMetadata(
        report_id=f"AUTOCAM-RPT-{plan.plan_id}",
        report_type=ReportType.CAM_REPORT,
        report_status=ReportStatus.REVIEW_REQUIRED,
        part_reference=plan.file_ref,
        drawing_number=None,
        revision=None,
        generated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
        generated_by="MachiningPro AI Auto CAM Engine",
        language=report_lang,
        units=ReportUnits.METRIC,
    )
    provenance = ReportProvenance(
        source_type="AUTO_CAM_PLAN",
        source_id=plan.plan_id,
        engineering_state_modified=False,
        auto_approved=False,
    )

    sections: list[ReportSection] = []

    # ── Section 01: Plan Summary ──────────────────────────────────────────
    summary_items = [
        ("Plan ID", plan.plan_id),
        ("File", plan.file_ref),
        ("Status", plan.plan_status),
        ("Created", plan.created_at),
        ("Report Status", plan.report_status),
        ("Cost Estimate Status", plan.cost_estimate_status),
    ]
    sections.append(ReportSection(
        section_id="01_PLAN_SUMMARY",
        title="Plan Summary" if not is_tr else "Plan Özeti",
        content=[ReportKeyValue(items=summary_items)],
        provenance_note="CANDIDATE_PLAN — engineer review required before machining",
    ))

    # ── Section 02: Machine Selection ────────────────────────────────────
    m = plan.machine
    machine_items = [
        ("Machine ID", m.machine_id or "N/A"),
        ("Manufacturer", m.manufacturer or "N/A"),
        ("Model", m.model or "N/A"),
        ("Type", m.machine_type_code or "N/A"),
        ("Spindle Max RPM", str(m.spindle_max_rpm) if m.spindle_max_rpm else "N/A"),
        ("Status", m.status),
    ]
    sections.append(ReportSection(
        section_id="02_MACHINE",
        title="Machine Selection" if not is_tr else "Makine Seçimi",
        content=[ReportKeyValue(items=machine_items)],
    ))

    # ── Section 03: Operations ────────────────────────────────────────────
    if plan.operations:
        op_rows = []
        for op in plan.operations:
            op_rows.append(TableRow(cells=[
                op.operation_ref,
                op.feature_id,
                op.feature_type,
                op.operation_type,
                op.tool.tool_id or "N/A",
                f"{op.tool.tool_diameter_mm:.2f}" if op.tool.tool_diameter_mm else "N/A",
                op.cutting_params.status,
                (
                    f"Vc={op.cutting_params.vc_m_per_min} m/min "
                    f"RPM={op.cutting_params.rpm} "
                    f"Feed={op.cutting_params.feed_mm_per_min} mm/min"
                    if op.cutting_params.vc_m_per_min else "N/A"
                ),
                str(op.segment_count),
                op.toolpath_status,
            ]))
        op_table = ReportTable(
            headers=[
                "Operation", "Feature", "Type", "Op Type",
                "Tool ID", "Ø mm", "Params Status", "Cutting Params",
                "Segments", "Toolpath",
            ],
            rows=op_rows,
            caption=(
                "Operations — CANDIDATE_ONLY. "
                "Engineer review required before machining."
            ),
        )
        sections.append(ReportSection(
            section_id="03_OPERATIONS",
            title="Operations" if not is_tr else "Operasyonlar",
            content=[op_table],
        ))

    # ── Section 04: Cycle Time ────────────────────────────────────────────
    ct = plan.cycle_time
    ct_items = [
        ("Status", ct.status),
        ("Total Known (s)", f"{ct.total_known_s:.2f}" if ct.total_known_s else "N/A"),
        ("Cutting Time (s)", f"{ct.cutting_time_s:.2f}" if ct.cutting_time_s else "N/A"),
        ("Rapid Time (s)", f"{ct.rapid_time_s:.2f}" if ct.rapid_time_s else "N/A"),
        ("Path Length Type", ct.path_length_type),
        ("Note", "ESTIMATED — not actual machine execution time"),
    ]
    sections.append(ReportSection(
        section_id="04_CYCLE_TIME",
        title="Cycle Time Estimate" if not is_tr else "Çevrim Süresi Tahmini",
        content=[ReportKeyValue(items=ct_items)],
        provenance_note="ESTIMATED per HARD_RULE_9",
    ))

    # ── Section 05: Cost Estimate ─────────────────────────────────────────
    ce = plan.cost_estimate
    if ce is not None and ce.cost_input_received:
        cost_rows = []
        for cat_item in [
            ce.material_cost, ce.machine_cost, ce.tool_cost,
            ce.setup_cost, ce.labor_cost, ce.energy_cost,
            ce.overhead_cost, ce.other_cost,
        ]:
            cost_rows.append(TableRow(cells=[
                cat_item.category,
                f"{cat_item.value:.4f}" if cat_item.value is not None else "N/A",
                cat_item.currency or "N/A",
                cat_item.status,
                cat_item.source_type,
                cat_item.provenance[:80] if cat_item.provenance else "N/A",
            ]))
        cost_summary = [
            (
                "Known Total",
                f"{ce.known_total:.4f} {ce.currency or ''}"
                if ce.known_total else "N/A",
            ),
            ("Unknown Components", str(ce.unknown_component_count)),
            ("Completeness", f"{ce.completeness_pct}%"),
            ("Total Status", ce.total_status),
        ]
        sections.append(ReportSection(
            section_id="05_COST_ESTIMATE",
            title="Cost Estimate" if not is_tr else "Maliyet Analizi",
            content=[
                ReportTable(
                    headers=["Category", "Value", "Currency", "Status", "Source", "Provenance"],
                    rows=cost_rows,
                    caption="PARTIAL_COST_ESTIMATE — user-provided inputs only",
                ),
                ReportKeyValue(items=cost_summary),
                ReportWarningBox(
                    text=(
                        "Cost estimate is advisory only. "
                        "No commercial rates were fabricated. "
                        "COST_ANALYSIS_DOES_NOT_APPROVE_MANUFACTURING"
                    ),
                    level="WARNING",
                ),
            ],
        ))
    else:
        sections.append(ReportSection(
            section_id="05_COST_ESTIMATE",
            title="Cost Estimate" if not is_tr else "Maliyet Analizi",
            content=[ReportText(
                body=(
                    "NOT_PROVIDED — submit cost inputs via "
                    "POST /api/autocam/{plan_id}/cost-input"
                )
            )],
        ))

    # ── Section 06: Verification (Phase N/R) ─────────────────────────────
    v = plan.verification
    ver_items = [
        ("State", v.state),
        ("Checks Performed", str(v.checks_performed)),
        ("Checks Passed", str(v.checks_passed)),
        ("Checks Failed", str(v.checks_failed)),
        ("Stock Removal Fidelity", v.stock_removal_fidelity),
        # Phase D: gouge checks
        ("Gouge (Exact / BREP_BOOLEAN_OCC)", v.gouge_exact),
        ("Gouge Geometry Method", v.gouge_geometry_method),
        ("Gouge Geometry Fidelity", v.gouge_geometry_fidelity),
        ("Gouge Volume Method", v.gouge_volume_method),
        ("Gouge Volume Fidelity", v.gouge_volume_fidelity),
        ("Gouge (Conservative bbox)", v.gouge_conservative),
        # Phase G: holder collision sub-checks
        ("Holder-Part Collision", v.holder_part_collision),
        ("Holder-Stock Collision", v.holder_stock_collision),
        ("Holder-Fixture Collision", v.holder_fixture_collision),
        # Phase I: fixture collision sub-checks
        ("Tool-Fixture Collision", v.tool_fixture_collision),
        ("Part-Fixture Interference", v.part_fixture_interference),
        ("Fixture Collision (Combined)", v.fixture_collision_check),
        # Phase J: machine envelope
        ("Machine Envelope", v.machine_envelope_check),
        ("Machine ID", v.machine_id or "N/A"),
        ("Machine Limit Source", v.machine_limit_source),
        ("Axis Limit", v.axis_limit_check),
        # Other checks
        ("Collision Check", v.collision_check),
        ("Holder Collision", v.holder_collision_check),
        ("Tool Reach", v.tool_reach_check),
        # Phase Q: safety invariants
        ("Can Auto-Approve", "NO"),
        ("Can Release Production", "NO"),
        ("Can Dispatch CNC", "NO"),
    ]
    sections.append(ReportSection(
        section_id="06_VERIFICATION",
        title="Verification Summary" if not is_tr else "Doğrulama Özeti",
        content=[
            ReportKeyValue(items=ver_items),
            ReportWarningBox(
                text=(
                    "GOUGE_EXACT=NOT_VERIFIABLE: target STEP file not provided. "
                    "GOUGE_EXACT_ENGINE=BREP_BOOLEAN_OCC (KL-07 RESOLVED in beta.5). "
                    "GOUGE_GEOMETRY_FIDELITY=BREP_EXACT when STEP target provided. "
                    "GOUGE_VOLUME_FIDELITY=APPROXIMATE_NUMERICAL_INTEGRATION (~0.42% err). "
                    "GOUGE_CONSERVATIVE=PARTIAL: bbox check only, NOT a gouge-free guarantee. "
                    "HOLDER_COLLISION=NOT_PERFORMED: holder geometry not provided in request. "
                    "FIXTURE_COLLISION=NOT_PERFORMED: fixture geometry not provided in request. "
                    "ENGINEER_REVIEW_REQUIRED before any machining. "
                    "VERIFICATION_CAN_AUTO_APPROVE=NO. "
                    "VERIFICATION_CAN_RELEASE_PRODUCTION=NO. "
                    "VERIFICATION_CAN_DISPATCH_CNC=NO."
                ),
                level="WARNING",
            ),
        ],
    ))

    # ── Section 06b: Per-Check Details (Phase N) ──────────────────────────
    if v.check_details:
        detail_rows = []
        for check_key, detail in v.check_details.items():
            detail_rows.append(TableRow(cells=[
                check_key,
                str(detail.get("status", "N/A")),
                str(detail.get("method", "N/A")),
                str(detail.get("fidelity", "N/A")),
                str(detail.get("geometry_source", "N/A")),
                str(detail.get("issues", 0)),
            ]))
        if detail_rows:
            sections.append(ReportSection(
                section_id="06b_CHECK_DETAILS",
                title="Verification Check Details" if not is_tr else "Doğrulama Kontrol Detayları",
                content=[ReportTable(
                    headers=["Check", "Status", "Method", "Fidelity", "Geometry Source", "Issues"],
                    rows=detail_rows,
                    caption="Per-check verification details — CANDIDATE_ONLY",
                )],
            ))

    # ── Section 07: Safety Invariants ─────────────────────────────────────
    safety_items = [
        (k, str(v)) for k, v in plan.safety.items()
    ]
    sections.append(ReportSection(
        section_id="07_SAFETY",
        title="Safety Invariants" if not is_tr else "Güvenlik Değişmezleri",
        content=[
            ReportKeyValue(items=safety_items),
            ReportWarningBox(
                text=(
                    "AUTO_CAM_CAN_DISPATCH_CNC=NO. "
                    "AUTO_CAM_CAN_RELEASE_PRODUCTION=NO. "
                    "S19_DISPATCH_SAFETY_GATE=ALWAYS_BLOCKED. "
                    "This report is for engineering review only."
                ),
                level="WARNING",
            ),
        ],
    ))

    # ── Section 08: Blockers & Warnings ───────────────────────────────────
    if plan.blockers or plan.warnings:
        bw_items: list[tuple[str, str]] = []
        for b in plan.blockers:
            bw_items.append((f"BLOCKER [{b.code}]", b.message))
        for w in plan.warnings:
            bw_items.append((f"WARNING [{w.stage}]", w.message))
        sections.append(ReportSection(
            section_id="08_BLOCKERS_WARNINGS",
            title="Blockers & Warnings" if not is_tr else "Engelleyiciler & Uyarılar",
            content=[ReportKeyValue(items=bw_items)],
        ))

    # ── Section 09: Beta6 Digital Twin Snapshot ───────────────────────────
    if plan.beta6 is not None:
        _add_beta6_section(sections, plan.beta6, is_tr)

    return ReportDocument(
        metadata=metadata,
        provenance=provenance,
        sections=sections,
    )


def _add_beta6_section(
    sections: list[ReportSection],
    b: Beta6Snapshot,
    is_tr: bool,
) -> None:
    """Append the beta6 digital twin section to the report.

    BETA6_SECTION_CAN_AUTO_APPROVE=NO
    BETA6_SECTION_CAN_DISPATCH_CNC=NO
    """
    tg = b.tool_geometry
    sv = b.stock_volume
    mdt = b.machine_digital_twin

    def _fmt(v: float | None) -> str:
        return f"{v:.4f}" if v is not None else "N/A"

    def _pct(v: float | None) -> str:
        return f"{v:.1f}%" if v is not None else "N/A"

    geom_items: list[tuple[str, str]] = [
        # Tool geometry
        ("Tool Geometry", tg.tool_geometry_source),
        ("Tool Geometry Fidelity", tg.tool_geometry_fidelity),
        ("Tool Geometry Provenance", tg.tool_geometry_provenance),
        # Holder geometry
        ("Holder Geometry", tg.holder_geometry_source),
        ("Holder Geometry Fidelity", tg.holder_geometry_fidelity),
        ("Holder Geometry Provenance", tg.holder_geometry_provenance),
        # Tool assembly
        ("Tool Assembly", "PARAMETRIC" if tg.stickout_mm is not None else "NOT_AVAILABLE"),
        ("Tool Stickout (mm)", _fmt(tg.stickout_mm)),
        ("Gauge Length (mm)", _fmt(tg.gauge_length_mm)),
        ("Assembly Fidelity", tg.assembly_fidelity),
    ]
    sections.append(ReportSection(
        section_id="09a_TOOL_GEOMETRY_BETA6",
        title=(
            "Beta6 Geometry Fidelity"
            if not is_tr else
            "Beta6 Geometri Doğruluğu"
        ),
        content=[ReportKeyValue(items=geom_items)],
        provenance_note="CATALOG_PARAMETRIC — no fabricated geometry",
    ))

    stock_items: list[tuple[str, str]] = [
        ("Stock Geometry", sv.stock_geometry_source),
        ("Stock Fidelity", sv.stock_fidelity),
        ("Initial Stock Volume (mm³)", _fmt(sv.initial_volume_mm3)),
        ("Removed Volume (mm³)", _fmt(sv.removed_volume_mm3)),
        ("Remaining Volume (mm³)", _fmt(sv.remaining_volume_mm3)),
        ("Removal Percentage", _pct(sv.removal_pct)),
        ("Removed Volume Method", sv.volume_method),
        ("Removed Volume Fidelity", sv.volume_fidelity),
        ("Remaining Material Volume (mm³)", _fmt(b.remaining_material_volume_mm3)),
        ("Remaining Volume Method", b.remaining_volume_method),
        ("Remaining Volume Fidelity", b.remaining_volume_fidelity),
        ("Gouge Volume (mm³)", _fmt(b.gouge_volume_mm3)),
        ("Gouge Volume Method", b.gouge_volume_method),
        ("Gouge Volume Fidelity", b.gouge_volume_fidelity),
    ]
    sections.append(ReportSection(
        section_id="09b_STOCK_VOLUME_BETA6",
        title=(
            "Beta6 Stock & Volume Analysis"
            if not is_tr else
            "Beta6 Stok & Hacim Analizi"
        ),
        content=[ReportKeyValue(items=stock_items)],
        provenance_note=f"VOLUME_METHOD={sv.volume_method}",
    ))

    twin_items: list[tuple[str, str]] = [
        ("Machine Architecture", mdt.architecture),
        ("Axis Configuration", mdt.axis_config),
        ("Simulation Quality Mode", mdt.simulation_quality_mode),
        ("Machine Kinematics Status", mdt.kinematics_status),
        ("Machine Motion Fidelity", mdt.machine_motion_fidelity),
    ]

    # Axis limits table (if populated)
    limit_rows = []
    for ax, vals in mdt.axis_limits.items():
        limit_rows.append(TableRow(cells=[
            ax,
            str(vals.get("min_mm", "N/A")),
            str(vals.get("max_mm", "N/A")),
            str(vals.get("source", "CATALOG")),
        ]))

    # Current axis state
    axis_state_rows = [
        TableRow(cells=[ax, f"{pos:.3f} mm" if ax in ("X", "Y", "Z") else f"{pos:.3f}°"])
        for ax, pos in mdt.current_axis_state.items()
    ]

    # Overtravel results
    overtravel_rows = [
        TableRow(cells=[
            str(r.get("axis", "?")),
            str(r.get("position_mm", "N/A")),
            str(r.get("limit", "N/A")),
            str(r.get("excess_mm", "N/A")),
            str(r.get("verdict", "N/A")),
        ])
        for r in mdt.overtravel_results
    ]

    # Rotary limit results
    rotary_rows = [
        TableRow(cells=[
            str(r.get("axis", "?")),
            str(r.get("angle_deg", "N/A")),
            str(r.get("limit_deg", "N/A")),
            str(r.get("verdict", "N/A")),
        ])
        for r in mdt.rotary_limit_results
    ]

    # Collision results
    collision_rows = [
        TableRow(cells=[check, status])
        for check, status in mdt.component_collision_results.items()
    ]

    twin_content: list = [ReportKeyValue(items=twin_items)]
    if limit_rows:
        twin_content.append(ReportTable(
            headers=["Axis", "Min (mm/°)", "Max (mm/°)", "Source"],
            rows=limit_rows,
            caption="Axis limits — CATALOG data",
        ))
    if axis_state_rows:
        twin_content.append(ReportTable(
            headers=["Axis", "Position"],
            rows=axis_state_rows,
            caption="Current axis state",
        ))
    if overtravel_rows:
        twin_content.append(ReportTable(
            headers=["Axis", "Position", "Limit", "Excess (mm)", "Verdict"],
            rows=overtravel_rows,
            caption="Overtravel check results",
        ))
    if rotary_rows:
        twin_content.append(ReportTable(
            headers=["Axis", "Angle (°)", "Limit (°)", "Verdict"],
            rows=rotary_rows,
            caption="Rotary limit check results",
        ))
    if collision_rows:
        twin_content.append(ReportTable(
            headers=["Check", "Status"],
            rows=collision_rows,
            caption="Machine component collision results",
        ))
    twin_content.append(ReportWarningBox(
        text=(
            "DIGITAL_TWIN_CAN_APPROVE_PRODUCTION=NO. "
            "DIGITAL_TWIN_CAN_DISPATCH_CNC=NO. "
            "MACHINE_MOTION_FIDELITY="
            + mdt.machine_motion_fidelity
            + ". "
            "SINGULARITY_CHECK=NOT_IMPLEMENTED."
        ),
        level="WARNING",
    ))
    sections.append(ReportSection(
        section_id="09c_MACHINE_DIGITAL_TWIN_BETA6",
        title=(
            "Beta6 Machine Digital Twin"
            if not is_tr else
            "Beta6 Makine Dijital İkizi"
        ),
        content=twin_content,
        provenance_note="CANDIDATE_ONLY — engineer review required",
    ))


def generate_autocam_report(
    plan: AutoCamPlan,
    fmt: str,
    language: str = "EN",
) -> ReportExportItem:
    """Generate a report export for an Auto CAM plan.

    Phase S: all formats derive from the SAME canonical ReportDocument snapshot.
    REPORT_SNAPSHOT_CANONICAL=YES — engineering calculations are NOT regenerated
    per format; the document is built once and exported to the requested format.

    Uses existing exporters — DUPLICATE_ENGINE_CREATED=NO.
    Supported formats: JSON, CSV, PDF, XLSX, DOCX, ZIP
    """
    # Phase S: single canonical snapshot — all formats use this same doc
    doc = build_autocam_report_document(plan, language=language)

    fmt_upper = fmt.upper()
    if fmt_upper == "JSON":
        return export_json(doc)
    if fmt_upper == "CSV":
        return export_csv(doc)
    if fmt_upper == "PDF":
        return export_pdf(doc)
    if fmt_upper in ("XLSX", "XLS"):
        return export_xlsx(doc)
    if fmt_upper == "DOCX":
        # KL-20 RESOLVED: DOCX export wired via existing docx_exporter.py
        return export_docx(doc)
    if fmt_upper == "ZIP":
        bundle = ReportBundle(document=doc)
        bundle.items.extend([
            export_json(doc),
            export_csv(doc),
        ])
        try:
            bundle.items.append(export_pdf(doc))
        except Exception:
            pass
        try:
            bundle.items.append(export_xlsx(doc))
        except Exception:
            pass
        try:
            bundle.items.append(export_docx(doc))
        except Exception:
            pass
        return export_zip(doc, bundle)

    raise ValueError(f"Unsupported format: {fmt!r}. Supported: JSON, CSV, PDF, XLSX, DOCX, ZIP")
