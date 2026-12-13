/**
 * Strictly static hackathon demonstration data for the VRISHABHA Organisation Portal.
 * Do NOT connect real organisation credentials or sensitive records here.
 */

export const DEMO_ORGANISATIONS = [
  {
    id: "org-green-city",
    name: "Green City Foundation",
    email: "contact@greencityfoundation.demo",
    password: "GreenCity@2026",
    category: "Environmental NGO & Civic Stewardship",
    coordinator: "Meera Deshmukh",
    phone: "+91 80 4120 8890",
    zoneFocus: "Vrishabhavathi West & Kengeri Corridor",
    registrationCode: "DEMO-NGO-BLR-014",
    memberCount: 142,
    statsByPeriod: {
      week: {
        monitoredNodes: 28,
        activeOperations: 9,
        resolvedReports: 16,
        avgResponseHours: "2.4h",
        readinessScore: 84,
      },
      month: {
        monitoredNodes: 28,
        activeOperations: 24,
        resolvedReports: 61,
        avgResponseHours: "2.8h",
        readinessScore: 82,
      },
      monsoon: {
        monitoredNodes: 34,
        activeOperations: 41,
        resolvedReports: 138,
        avgResponseHours: "2.1h",
        readinessScore: 87,
      },
    },
    chartSeries: [
      { label: "Mon", cleared: 5, reported: 7 },
      { label: "Tue", cleared: 8, reported: 6 },
      { label: "Wed", cleared: 6, reported: 9 },
      { label: "Thu", cleared: 10, reported: 8 },
      { label: "Fri", cleared: 9, reported: 7 },
      { label: "Sat", cleared: 12, reported: 5 },
    ],
    activities: [
      {
        id: "act-gc-1",
        time: "18 mins ago",
        title: "Volunteer Desilting Drive Scheduled",
        detail: "18 volunteers assigned to Kengeri Satellite Town Storm Culvert.",
        type: "dispatch",
      },
      {
        id: "act-gc-2",
        time: "1 hour ago",
        title: "Citizen Trash-Trap Verification Completed",
        detail: "Verified organic leaf blockage cleared near Rajarajeshwari Nagar Gate.",
        type: "resolved",
      },
      {
        id: "act-gc-3",
        time: "4 hours ago",
        title: "Pre-Monsoon Community Briefing Published",
        detail: "Ward 159 resident associations notified on rainwater grate etiquette.",
        type: "info",
      },
    ],
    reports: [
      {
        id: "ORG-RPT-101",
        location: "Kengeri Storm Inlet 04",
        category: "Plastic & Solid Waste Trap",
        severity: "High",
        submittedAt: "Today, 09:40 AM",
        status: "Pending Review",
        summary: "Accumulated carry bags obstructing roadside grate inflow near bus bay.",
      },
      {
        id: "ORG-RPT-102",
        location: "RR Nagar Arch Reach",
        category: "Organic Leaves & Branches",
        severity: "Moderate",
        submittedAt: "Today, 08:15 AM",
        status: "Acknowledged",
        summary: "Post-wind fallen twigs slowing secondary drain discharge.",
      },
      {
        id: "ORG-RPT-103",
        location: "Deepanjali Nagar Walk",
        category: "Community Awareness Request",
        severity: "Low",
        submittedAt: "Yesterday",
        status: "Completed",
        summary: "Storm grate mesh cleaned and geo-tagged by student eco-club.",
      },
    ],
    notifications: [
      {
        id: "notif-gc-1",
        severity: "high",
        title: "Elevated Debris Index in West Basin",
        body: "3 sensorless grates flagged for preventive community sweep before evening showers.",
        time: "12 mins ago",
        unread: true,
      },
      {
        id: "notif-gc-2",
        severity: "info",
        title: "Weekly Civic Coordination Sync",
        body: "BBMP Ward 159 field liaison confirmed Saturday morning joint inspection.",
        time: "2 hours ago",
        unread: true,
      },
    ],
  },
  {
    id: "org-bengaluru-municipal",
    name: "Bengaluru Municipal Services",
    email: "ops@bengalurumunicipal.demo",
    password: "Municipal@2026",
    category: "Municipal Stormwater Operations Partner",
    coordinator: "Karthik Gowda",
    phone: "+91 80 2297 5510",
    zoneFocus: "Nayandahalli & Outer Ring Road Junction",
    registrationCode: "DEMO-MUNI-BLR-002",
    memberCount: 86,
    statsByPeriod: {
      week: {
        monitoredNodes: 44,
        activeOperations: 14,
        resolvedReports: 29,
        avgResponseHours: "1.6h",
        readinessScore: 79,
      },
      month: {
        monitoredNodes: 44,
        activeOperations: 48,
        resolvedReports: 112,
        avgResponseHours: "1.8h",
        readinessScore: 81,
      },
      monsoon: {
        monitoredNodes: 52,
        activeOperations: 67,
        resolvedReports: 214,
        avgResponseHours: "1.4h",
        readinessScore: 86,
      },
    },
    chartSeries: [
      { label: "Mon", cleared: 9, reported: 11 },
      { label: "Tue", cleared: 12, reported: 10 },
      { label: "Wed", cleared: 11, reported: 13 },
      { label: "Thu", cleared: 14, reported: 9 },
      { label: "Fri", cleared: 13, reported: 11 },
      { label: "Sat", cleared: 16, reported: 8 },
    ],
    activities: [
      {
        id: "act-bm-1",
        time: "9 mins ago",
        title: "Jetting Suction Unit Dispatched",
        detail: "Unit JSU-07 deployed to Nayandahalli Underpass SWD Culvert.",
        type: "dispatch",
      },
      {
        id: "act-bm-2",
        time: "42 mins ago",
        title: "Silt Dewatering Completed",
        detail: "Extracted 2.4 tonnes of sediment from Silk Board feeder channel.",
        type: "resolved",
      },
      {
        id: "act-bm-3",
        time: "3 hours ago",
        title: "Shift Handover Inspection Signed",
        detail: "East-South Rapid Response Squad confirmed pump standby readiness.",
        type: "info",
      },
    ],
    reports: [
      {
        id: "ORG-RPT-201",
        location: "Nayandahalli Flyover Underpass",
        category: "Silt & Sediment Accumulation",
        severity: "Critical",
        submittedAt: "Today, 10:05 AM",
        status: "Pending Review",
        summary: "Rapid water level rise detected along arterial underpass apron.",
      },
      {
        id: "ORG-RPT-202",
        location: "Hosur Road Service Lane",
        category: "Structural Grate Damage",
        severity: "High",
        submittedAt: "Today, 07:50 AM",
        status: "Dispatched",
        summary: "Maintenance crew en route to replace fractured cast-iron cover.",
      },
      {
        id: "ORG-RPT-203",
        location: "Bapuji Nagar Feeder Drain",
        category: "Mixed Solid Waste",
        severity: "Moderate",
        submittedAt: "Yesterday",
        status: "Completed",
        summary: "Cleared and photographic verification attached in maintenance log.",
      },
    ],
    notifications: [
      {
        id: "notif-bm-1",
        severity: "critical",
        title: "Underpass Rapid Drawdown Advisory",
        body: "Nayandahalli corridor shows 78% threshold utilization under peak rainfall model.",
        time: "6 mins ago",
        unread: true,
      },
      {
        id: "notif-bm-2",
        severity: "warning",
        title: "Pump Station Standby Check",
        body: "Verify diesel generator telemetry before 18:00 monsoon shift changeover.",
        time: "1 hour ago",
        unread: true,
      },
    ],
  },
  {
    id: "org-urban-infra",
    name: "Urban Infrastructure Solutions",
    email: "engineering@urbaninfra.demo",
    password: "UrbanInfra@2026",
    category: "Smart Culvert & Sensor Systems Partner",
    coordinator: "Divya Subramanian",
    phone: "+91 80 4901 3344",
    zoneFocus: "Peenya Industrial & Mysore Road Basins",
    registrationCode: "DEMO-INFRA-BLR-009",
    memberCount: 54,
    statsByPeriod: {
      week: {
        monitoredNodes: 36,
        activeOperations: 7,
        resolvedReports: 19,
        avgResponseHours: "1.9h",
        readinessScore: 91,
      },
      month: {
        monitoredNodes: 36,
        activeOperations: 22,
        resolvedReports: 74,
        avgResponseHours: "2.0h",
        readinessScore: 89,
      },
      monsoon: {
        monitoredNodes: 42,
        activeOperations: 35,
        resolvedReports: 149,
        avgResponseHours: "1.7h",
        readinessScore: 92,
      },
    },
    chartSeries: [
      { label: "Mon", cleared: 6, reported: 5 },
      { label: "Tue", cleared: 7, reported: 7 },
      { label: "Wed", cleared: 9, reported: 6 },
      { label: "Thu", cleared: 8, reported: 8 },
      { label: "Fri", cleared: 11, reported: 6 },
      { label: "Sat", cleared: 10, reported: 4 },
    ],
    activities: [
      {
        id: "act-ui-1",
        time: "25 mins ago",
        title: "Ultrasonic Depth Node Calibrated",
        detail: "Zero-offset calibration verified for Peenya Industrial SWD-12 (Demo).",
        type: "resolved",
      },
      {
        id: "act-ui-2",
        time: "2 hours ago",
        title: "Battery & LoRaWAN Link Diagnostic",
        detail: "Scheduled packet-loss inspection queued for Mysore Road Bridge sensor.",
        type: "dispatch",
      },
      {
        id: "act-ui-3",
        time: "5 hours ago",
        title: "Acoustic Flow Model Updated",
        detail: "Uploaded updated culvert cross-section coefficients for simulation testing.",
        type: "info",
      },
    ],
    reports: [
      {
        id: "ORG-RPT-301",
        location: "Peenya Phase II Cross Drain",
        category: "Telemetry Outage / Fault",
        severity: "High",
        submittedAt: "Today, 09:10 AM",
        status: "Pending Review",
        summary: "Simulated battery voltage sag requires enclosure inspection.",
      },
      {
        id: "ORG-RPT-302",
        location: "Mysore Road Toll Gate",
        category: "Flow Sensor Fouling",
        severity: "Moderate",
        submittedAt: "Today, 06:30 AM",
        status: "Acknowledged",
        summary: "Acoustic transducer lens wipe queued with field engineering team.",
      },
      {
        id: "ORG-RPT-303",
        location: "Magadi Road Junction Box",
        category: "Gateway Uptime Verification",
        severity: "Low",
        submittedAt: "Yesterday",
        status: "Completed",
        summary: "99.4% packet delivery confirmed across 7-day diagnostic window.",
      },
    ],
    notifications: [
      {
        id: "notif-ui-1",
        severity: "warning",
        title: "Simulated Sensor Offline Alert",
        body: "Peenya Phase II node entered Offline state — check gateway telemetry.",
        time: "19 mins ago",
        unread: true,
      },
      {
        id: "notif-ui-2",
        severity: "info",
        title: "Calibration Audit Ready",
        body: "All 36 demo instrumentation profiles exported for engineering review.",
        time: "3 hours ago",
        unread: false,
      },
    ],
  },
];

export function validateDemoOrganisationCredentials(organisationName, email, password) {
  const cleanName = (organisationName || "").trim().toLowerCase();
  const cleanEmail = (email || "").trim().toLowerCase();
  const cleanPw = password || "";

  if (!cleanName || !cleanEmail || !cleanPw) {
    return { ok: false, errorKey: "orgAuth.errEmptyFields" };
  }

  const match = DEMO_ORGANISATIONS.find(
    (org) =>
      org.name.toLowerCase() === cleanName &&
      org.email.toLowerCase() === cleanEmail &&
      org.password === cleanPw
  );

  if (!match) {
    return { ok: false, errorKey: "orgAuth.errInvalidCreds" };
  }

  return { ok: true, organisation: match };
}
