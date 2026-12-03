// Company details and default terms, taken from the current GOPL quotation (CPB classic series 1 ton.docx).
export const COMPANY = {
  name: "GLOBE OVERSEAS PVT. LTD.",
  signatory: "Vipin Mittal (Dir.)",
  signFor: "For GLOBE OVERSEAS (P) LTD.",
  footer: [
    "Registered Office : B-9, DSIIDC Engineering Complex, Mangolpuri Industrial Area, Phase -1, New Delhi – 110083 Ph :- 011-46802215 / 9811628456 | Email id :- goplseas@gmail.com | CIN No. U74899DL1995PTC068694",
    "Works 1: F-76, Sector – 2, DSIIDC Industrial Area, Bawana, New Delhi – 110039",
    "Works 2 : Khewat No. 646 Khasra No.178, Beri Kultana Road, Sampla, Distt. Rohtak, Haryana – 124501",
  ],
};

const BAWANA = "F-76, Sector – 2, DSIIDC Industrial Area, Bawana, New Delhi – 110039";
const SAMPLA = "Khewat No. 646 Khasra No.178, Beri Kultana Road, Sampla, Distt. Rohtak, Haryana – 124501";

/** The plant a quote is supplied from. It sets the ex-works line and the billing address. */
export const PLANTS = {
  bawana: { label: "Plant 1: Bawana", place: "New Delhi", terms: { PRICES: "Prices are Ex-our Works, Bawana (DELHI)", "BILLING ADDRESS": BAWANA } },
  sampla: { label: "Plant 2: Sampla", place: "Haryana", terms: { PRICES: "Prices are Ex-our Works, Sampla (HARYANA)", "BILLING ADDRESS": SAMPLA } },
};

export const DEFAULT_TERMS = [
  { title: "PRICES", text: "Prices are Ex-our Works, Sampla (HARYANA)" },
  { title: "GST", text: "@ 18% Shall be charged extra on supply, erection & Commissioning and freight charges." },
  { title: "PAYMENT", text: "@100% advance along with Taxes against PI prior to dispatch." },
  { title: "DELIVERY", text: "Ready Stock" },
  { title: "WARRANTY", text: "Warranty is provided for the repair/ replacement of any part’s found defective in material or workmanship within 12 months from the date of supply (against any manufacturing defect)." },
  { title: "VALIDITY OF OFFER", text: "This offer is valid for 30 days" },
  { title: "PACKING & FORWARDING", text: "@5% Extra" },
  { title: "CORRESPONDENCE ADDRESS", text: "B-9, DSIIDC Engineering Complex, Mangolpuri Industrial Area, Phase -1, New Delhi – 110083" },
  { title: "BILLING ADDRESS", text: SAMPLA },
  { title: "FORCE MAJEURE", text: "The performance of this contact depends on force majeure conditions such as war, riots, civil unrest, natural calamities, govt. embargoes etc. and the same is null and void owing to the above factors." },
];
