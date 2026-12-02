// Inline SVG icons (24px grid, 1.75 stroke, rounded). One consistent set; no emoji.
const P = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  calc: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 7h8M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01M8 18h.01M12 18h4"/>',
  file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  plus: '<path d="M12 5v14M5 12h14"/>', minus: '<path d="M5 12h14"/>', x: '<path d="M6 6l12 12M18 6 6 18"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
  download: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>', check: '<path d="m5 12 5 5 9-10"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.7 7L4 20l1.1-5A8 8 0 1 1 21 12z"/>',
  share: '<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="m8.2 10.8 7.6-3.6M8.2 13.2l7.6 3.6"/>',
  print: '<path d="M7 8V3h10v5M7 17H5a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M7 14h10v7H7z"/>',
  word: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M8.5 12.5l1.5 5 2-5 2 5 1.5-5"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/>', copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>', alert: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/>',
  right: '<path d="m9 6 6 6-6 6"/>', left: '<path d="m15 6-6 6 6 6"/>', phone: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/>',
  upload: '<path d="M12 16V5M7 9l5-5 5 5M5 20h14"/>',
  // product families
  chain: '<rect x="2.5" y="9" width="12" height="6" rx="3"/><rect x="9.5" y="9" width="12" height="6" rx="3"/>',
  trolley: '<path d="M3 4h18"/><circle cx="8" cy="7.5" r="1.6"/><circle cx="16" cy="7.5" r="1.6"/><path d="M6 10h12v5H6zM12 15v3"/><path d="M9.5 18h5"/>',
  hoist: '<rect x="5" y="3" width="14" height="9" rx="2"/><path d="M9 7h6M12 12v4"/><path d="M12 16a2.5 2.5 0 1 1-2.5 2.5"/>',
  rope: '<rect x="3" y="3" width="18" height="8" rx="2"/><path d="M7 3v8M10 3v8M13 3v8M16 3v8"/><path d="M12 11v6"/><path d="M12 17a2.5 2.5 0 1 1-2.5 2.5"/>',
  winch: '<rect x="3" y="7" width="18" height="9" rx="2"/><path d="M8 7v9M16 7v9M2 20h20M12 16v4"/>',
  'winch-manual': '<rect x="3" y="7" width="14" height="9" rx="2"/><path d="M7 7v9M13 7v9M17 11h4l1 4M2 20h20"/>',
  hydraulic: '<rect x="3" y="8" width="11" height="6" rx="1"/><path d="M14 11h7M5 18h14M7 14v4M12 14v4"/>',
  gantry: '<path d="M3 5h18M6 5 3 20M18 5l3 15M6 11h12"/><path d="M12 5v6"/>',
  tripod: '<path d="M12 3v3M12 6 5 21M12 6l7 15M12 6v15"/><circle cx="12" cy="3" r="1"/>',
  pallet: '<path d="M3 15h13l4-6"/><path d="M3 18h17"/><circle cx="6" cy="20.5" r="1"/><circle cx="17" cy="20.5" r="1"/><path d="M17 9 15 4"/>',
};
export const icon = (name, size) =>
  `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"${size ? ` style="width:${size}px;height:${size}px"` : ""}>${P[name] || P.info}</svg>`;
