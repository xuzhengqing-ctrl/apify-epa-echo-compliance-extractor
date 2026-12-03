from __future__ import annotations

import asyncio
import re
from typing import Any
import httpx
from apify import Actor

FACILITIES_SEARCH_URL = "https://echodata.epa.gov/echo/echo_rest_services.get_facilities"
FACILITIES_QID_URL = "https://echodata.epa.gov/echo/echo_rest_services.get_qid"


def clean_str(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def to_float_opt(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("$", "")
        if not cleaned or cleaned.lower() in {"null", "none", "n/a", "-"}:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def to_int_opt(value: Any) -> int | None:
    num = to_float_opt(value)
    return int(round(num)) if num is not None else None


def to_int(value: Any, default: int = 0) -> int:
    num = to_int_opt(value)
    return num if num is not None else default


def is_yes(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return clean_str(value).upper() in {"Y", "YES", "1", "TRUE"}


def split_code_list(value: Any) -> list[str]:
    text = clean_str(value)
    if not text:
        return []
    parts = re.split(r"[\s,;]+", text)
    out: list[str] = []
    seen: set[str] = set()
    for p in parts:
        cleaned = p.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out


def compute_risk_score(
    is_snc: bool,
    qtrs_nc: int,
    formal_actions: int,
    penalties_usd: float,
    status_text: str,
) -> int:
    score = 0
    low_status = status_text.lower()
    if is_snc:
        score += 35
    elif "violation" in low_status and "no violation" not in low_status:
        score += 20
    elif qtrs_nc > 0:
        score += 10

    score += min(20, max(0, formal_actions) * 5)
    score += min(20, int(round((min(12, max(0, qtrs_nc)) / 12.0) * 20)))

    if penalties_usd >= 500_000:
        score += 25
    elif penalties_usd >= 100_000:
        score += 18
    elif penalties_usd >= 10_000:
        score += 12
    elif penalties_usd > 0:
        score += 6

    return min(100, score)


def transform_facility(f: dict[str, Any]) -> dict[str, Any]:
    registry_id = clean_str(f.get("RegistryID"))
    street = clean_str(f.get("FacStreet"))
    city = clean_str(f.get("FacCity"))
    state = clean_str(f.get("FacState")).upper()
    zip_code = clean_str(f.get("FacZip"))
    county = clean_str(f.get("FacStdCountyName") or f.get("FacCounty"))

    full_addr = ", ".join(p for p in [street, city, state, zip_code] if p)

    media_map = [
        ("CAA", "CAAFlag"),
        ("CWA", "CWAFlag"),
        ("RCRA", "RCRAFlag"),
        ("SDWA", "SDWAFlag"),
        ("TRI", "TRIFlag"),
        ("GHG", "GHGFlag"),
    ]
    programs = [code for code, flag_key in media_map if is_yes(f.get(flag_key))]

    is_snc = is_yes(f.get("FacSNCFlg") or f.get("FacCurrSncFlg"))
    status_text = clean_str(f.get("FacCurrComplianceStatus") or f.get("FacComplianceStatus"))
    qtrs_nc = to_int_opt(f.get("FacQtrsWithNC"))
    inspections = to_int_opt(f.get("FacInspectionCount"))
    informal = to_int_opt(f.get("FacInformalCount"))
    formal = to_int_opt(f.get("FacFormalActionCount"))
    penalties = to_float_opt(f.get("FacTotalPenalties"))
    penalty_count = to_int_opt(f.get("FacPenaltyCount"))
    last_penalty_amt = to_float_opt(f.get("FacLastPenaltyAmt"))

    risk_score = compute_risk_score(
        is_snc=is_snc,
        qtrs_nc=qtrs_nc or 0,
        formal_actions=formal or 0,
        penalties_usd=penalties or 0.0,
        status_text=status_text,
    )

    naics_codes = split_code_list(f.get("FacNAICSCodes"))
    sic_codes = split_code_list(f.get("FacSICCodes"))

    permit_ids: dict[str, str] = {}
    for label, key in (
        ("AIR", "AIRIDs"),
        ("NPDES", "NPDESIDs"),
        ("RCRA", "RCRAIDs"),
        ("SDWA", "SDWAIDs"),
        ("TRI", "TRIIDs"),
        ("GHG", "GHGIDs"),
    ):
        val = clean_str(f.get(key))
        if val:
            permit_ids[label] = val

    return {
        "registryId": registry_id,
        "facilityName": clean_str(f.get("FacName")),
        "streetAddress": street,
        "city": city,
        "state": state,
        "zipCode": zip_code,
        "county": county,
        "epaRegion": clean_str(f.get("FacEPARegion")),
        "fullAddress": full_addr,
        "latitude": to_float_opt(f.get("FacLat")),
        "longitude": to_float_opt(f.get("FacLong")),
        "isActive": is_yes(f.get("FacActiveFlag")),
        "isFederalFacility": is_yes(f.get("FacFederalFlg")),
        "mediaPrograms": programs,
        "mediaProgramsSummary": ", ".join(programs),
        "isSignificantViolator": is_snc,
        "currentComplianceStatus": status_text,
        "programsWithSnc": clean_str(f.get("FacProgramsWithSNC")),
        "quartersWithNoncompliance": qtrs_nc,
        "inspectionCount5Yr": inspections,
        "lastInspectionDate": clean_str(f.get("FacDateLastInspection")),
        "informalActionCount5Yr": informal,
        "lastInformalActionDate": clean_str(f.get("FacDateLastInformalAction")),
        "formalActionCount5Yr": formal,
        "lastFormalActionDate": clean_str(f.get("FacDateLastFormalAction")),
        "totalPenaltiesUsd": round(penalties, 2) if penalties is not None else 0.0,
        "penaltyCount5Yr": penalty_count,
        "lastPenaltyDate": clean_str(f.get("FacDateLastPenalty")),
        "lastPenaltyAmountUsd": round(last_penalty_amt, 2) if last_penalty_amt is not None else None,
        "naicsCodes": naics_codes[:15],
        "sicCodes": sic_codes[:15],
        "permitIds": permit_ids if permit_ids else None,
        "complianceRiskScore": risk_score,
        "dfrUrl": f"https://echo.epa.gov/detailed-facility-report?fid={registry_id}" if registry_id else "",
    }


async def fetch_echo_json(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, Any],
) -> dict[str, Any] | None:
    for attempt in range(1, 4):
        try:
            resp = await client.get(url, params=params)
            if resp.status_code in {429, 500, 502, 503, 504}:
                await asyncio.sleep(1.5 * attempt)
                continue
            resp.raise_for_status()
            payload = resp.json()
            return payload if isinstance(payload, dict) else None
        except Exception as exc:
            if attempt == 3:
                Actor.log.warning(f"EPA ECHO request failed ({url}): {exc}")
                return None
            await asyncio.sleep(1.0 * attempt)
    return None


async def query_facilities_by_params(
    client: httpx.AsyncClient,
    search_params: dict[str, Any],
    target_pool: int,
) -> tuple[int, list[dict[str, Any]]]:
    page_size = min(500, max(100, target_pool))
    init_params = {
        "output": "JSON",
        "responseset": str(page_size),
        **search_params,
    }
    init_payload = await fetch_echo_json(client, FACILITIES_SEARCH_URL, init_params)
    if not init_payload:
        return 0, []

    results_meta = init_payload.get("Results") if isinstance(init_payload.get("Results"), dict) else {}
    err_obj = results_meta.get("Error")
    if isinstance(err_obj, dict) and err_obj.get("ErrorMessage"):
        Actor.log.warning(f"EPA ECHO query returned error: {err_obj.get('ErrorMessage')}")
        return 0, []

    qid = clean_str(results_meta.get("QueryID"))
    total_rows = to_int(results_meta.get("QueryRows"), 0)
    if not qid or total_rows == 0:
        return total_rows, []

    facilities: list[dict[str, Any]] = []
    max_pages = min(10, (target_pool + page_size - 1) // page_size + 1)

    for page_no in range(1, max_pages + 1):
        qid_payload = await fetch_echo_json(
            client,
            FACILITIES_QID_URL,
            {
                "output": "JSON",
                "qid": qid,
                "pageno": str(page_no),
                "responseset": str(page_size),
            },
        )
        if not qid_payload:
            break
        q_results = qid_payload.get("Results") if isinstance(qid_payload.get("Results"), dict) else {}
        rows = q_results.get("Facilities")
        if not isinstance(rows, list) or not rows:
            break
        for row in rows:
            if isinstance(row, dict):
                facilities.append(row)
        if len(facilities) >= target_pool or len(rows) < page_size:
            break
        await asyncio.sleep(0.25)

    return total_rows, facilities


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        state = clean_str(actor_input.get("state")).upper()
        city = clean_str(actor_input.get("city"))
        zip_code = re.sub(r"\D", "", str(actor_input.get("zipCode") or ""))[:5]
        facility_name = clean_str(actor_input.get("facilityName"))
        naics_code = re.sub(r"\D", "", str(actor_input.get("naicsCode") or ""))[:6]

        media_program = clean_str(actor_input.get("mediaProgram")).upper() or "ALL"
        if media_program not in {"ALL", "CAA", "CWA", "RCRA", "SDWA", "TRI", "GHG"}:
            media_program = "ALL"

        violation_filter = clean_str(actor_input.get("violationFilter")).lower() or "formal_actions"
        if violation_filter not in {"formal_actions", "significant_violators", "recent_noncompliance", "all"}:
            violation_filter = "formal_actions"

        active_only = bool(actor_input.get("activeOnly", True))
        min_penalties = max(0.0, to_float_opt(actor_input.get("minPenaltiesUsd")) or 0.0)

        raw_reg_ids = actor_input.get("registryIds")
        direct_ids: list[str] = []
        seen_direct: set[str] = set()
        if isinstance(raw_reg_ids, list):
            for entry in raw_reg_ids:
                cleaned = re.sub(r"\s+", "", str(entry or "")).upper()
                if cleaned and cleaned not in seen_direct:
                    seen_direct.add(cleaned)
                    direct_ids.append(cleaned)

        sort_by = clean_str(actor_input.get("sortBy")).lower() or "penalties_desc"
        valid_sorts = {
            "penalties_desc",
            "risk_score_desc",
            "noncompliance_desc",
            "formal_actions_desc",
            "inspections_desc",
            "name_asc",
        }
        if sort_by not in valid_sorts:
            sort_by = "penalties_desc"

        max_items = max(1, min(to_int(actor_input.get("maxItems"), 100), 2000))

        headers = {
            "User-Agent": "US-EPA-ECHO-Compliance-Extractor/1.0",
            "Accept": "application/json",
        }

        raw_facilities: list[dict[str, Any]] = []
        total_available = 0

        async with httpx.AsyncClient(timeout=35.0, follow_redirects=True, headers=headers) as client:
            if direct_ids:
                sem = asyncio.Semaphore(5)

                async def lookup_one(pid: str) -> list[dict[str, Any]]:
                    async with sem:
                        _, rows = await query_facilities_by_params(client, {"p_pid": pid}, target_pool=20)
                        return rows

                batches = await asyncio.gather(*(lookup_one(pid) for pid in direct_ids[:max_items]))
                for batch in batches:
                    raw_facilities.extend(batch)
                total_available = len(raw_facilities)
            else:
                search_params: dict[str, Any] = {}
                if state and len(state) == 2:
                    search_params["p_st"] = state
                if city:
                    search_params["p_ct"] = city
                if zip_code and len(zip_code) == 5:
                    search_params["p_zip"] = zip_code
                if facility_name:
                    search_params["p_fn"] = facility_name
                if naics_code:
                    search_params["p_ncs"] = naics_code
                if active_only:
                    search_params["p_act"] = "Y"

                if violation_filter == "formal_actions":
                    search_params["p_fea"] = "W"
                    search_params["p_feay"] = "5"
                elif violation_filter in {"significant_violators", "recent_noncompliance"}:
                    search_params["p_qiv"] = "GT1"

                if not any(k in search_params for k in ("p_st", "p_ct", "p_zip", "p_fn", "p_ncs")):
                    search_params["p_st"] = "TX"

                needs_wide_pool = bool(
                    media_program != "ALL"
                    or min_penalties > 0
                    or violation_filter == "significant_violators"
                    or sort_by in {"penalties_desc", "risk_score_desc", "formal_actions_desc"}
                )
                target_pool = min(2000, max(max_items * 4, 400)) if needs_wide_pool else max_items
                total_available, raw_facilities = await query_facilities_by_params(
                    client,
                    search_params,
                    target_pool=target_pool,
                )

        records: list[dict[str, Any]] = []
        seen_keys: set[str] = set()

        for row in raw_facilities:
            rec = transform_facility(row)
            dedup_key = rec["registryId"] or f"{rec['facilityName']}:{rec['city']}:{rec['state']}"
            if not dedup_key or dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            if not direct_ids:
                if media_program != "ALL" and media_program not in rec["mediaPrograms"]:
                    continue
                if violation_filter == "formal_actions" and (rec["formalActionCount5Yr"] or 0) <= 0:
                    continue
                if violation_filter == "significant_violators" and not rec["isSignificantViolator"]:
                    continue
                if min_penalties > 0 and (rec["totalPenaltiesUsd"] or 0.0) < min_penalties:
                    continue

            records.append(rec)

        if sort_by == "risk_score_desc":
            records.sort(
                key=lambda r: (r.get("complianceRiskScore") or 0, r.get("totalPenaltiesUsd") or 0.0),
                reverse=True,
            )
        elif sort_by == "noncompliance_desc":
            records.sort(
                key=lambda r: (r.get("quartersWithNoncompliance") or 0, r.get("totalPenaltiesUsd") or 0.0),
                reverse=True,
            )
        elif sort_by == "formal_actions_desc":
            records.sort(
                key=lambda r: (r.get("formalActionCount5Yr") or 0, r.get("totalPenaltiesUsd") or 0.0),
                reverse=True,
            )
        elif sort_by == "inspections_desc":
            records.sort(
                key=lambda r: (r.get("inspectionCount5Yr") or 0, r.get("formalActionCount5Yr") or 0),
                reverse=True,
            )
        elif sort_by == "name_asc":
            records.sort(key=lambda r: (r.get("facilityName") or "").lower())
        else:
            records.sort(
                key=lambda r: (r.get("totalPenaltiesUsd") or 0.0, r.get("formalActionCount5Yr") or 0),
                reverse=True,
            )

        final_records = records[:max_items]

        chunk_size = 200
        for i in range(0, len(final_records), chunk_size):
            await Actor.push_data(final_records[i : i + chunk_size])

        Actor.log.info(
            f"Extraction complete: total_matches={total_available}, scanned={len(raw_facilities)}, matched={len(records)}, exported={len(final_records)} EPA ECHO facilities."
        )
