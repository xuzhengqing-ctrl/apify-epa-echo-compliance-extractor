US EPA ECHO Environmental Compliance and Violations Extractor

Extract structured US environmental compliance, permit, inspection, noncompliance, and enforcement penalty intelligence directly from the official US Environmental Protection Agency (EPA) Enforcement and Compliance History Online (ECHO) public REST API. Covers over 1.5 million regulated industrial, energy, chemical, manufacturing, and municipal facilities across Clean Air Act (CAA), Clean Water Act (CWA/NPDES), Hazardous Waste (RCRA), Safe Drinking Water (SDWA), Toxics Release Inventory (TRI), and Greenhouse Gas (GHG) programs. Built for ESG analysts, commercial real estate environmental due diligence teams, industrial supply-chain risk platforms, environmental law firms, and insurance underwriters.

Key Features

1. Official Two-Step ECHO REST Extraction: Queries EPA ECHO get_facilities and get_qid endpoints natively to retrieve clean JSON facility records with zero browser overhead, zero API keys, and zero proxy costs.
2. Enforcement, Penalty & Risk Signals: Captures 12-quarter noncompliance counts, Significant / High-Priority Violator (SNC/HPV) flags, 5-year inspection counts, informal and formal enforcement action counts, normalized USD penalty totals, NAICS/SIC codes, permit IDs, and a deterministic 0 to 100 environmental compliance risk score.
3. Precision Targeting & Direct FRS Lookup: Filter by US state, city, ZIP code, facility name, NAICS industry prefix, EPA media program (CAA, CWA, RCRA, SDWA, TRI, GHG), compliance filter, minimum USD penalties, or batch-screen exact 12-digit EPA FRS Registry IDs.
4. Client-Side Priority Ranking: Automatically ranks extracted facilities by highest total penalties USD, highest compliance risk score, most noncompliance quarters, most formal enforcement actions, or inspection frequency.

Common Use Cases

1. Commercial Real Estate & M&A Environmental Due Diligence: Screen target industrial sites or portfolios by state, ZIP code, facility name, or EPA FRS Registry ID for active violations and past enforcement penalties.
2. ESG & Manufacturing Supply Chain Monitoring: Track chemical, energy, metal, and manufacturing suppliers by NAICS code to flag Significant Noncompliance (SNC) status and recurring environmental fines.
3. Insurance Underwriting & Legal Research: Export high-penalty EPA enforcement facilities with coordinates, permit IDs, and direct Detailed Facility Report (DFR) URLs for risk modeling.

Output Fields

Each exported record includes: registryId, facilityName, streetAddress, city, state, zipCode, county, epaRegion, fullAddress, latitude, longitude, isActive, isFederalFacility, mediaPrograms, mediaProgramsSummary, isSignificantViolator, currentComplianceStatus, programsWithSnc, quartersWithNoncompliance, inspectionCount5Yr, lastInspectionDate, informalActionCount5Yr, lastInformalActionDate, formalActionCount5Yr, lastFormalActionDate, totalPenaltiesUsd, penaltyCount5Yr, lastPenaltyDate, lastPenaltyAmountUsd, naicsCodes, sicCodes, permitIds, complianceRiskScore, dfrUrl.
