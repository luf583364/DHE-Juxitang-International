// One 24-unit grid, rounded 1.7-unit strokes. Decorative icons never replace labels.
const paths = {
  lock:'<rect x="4" y="10" width="16" height="12" rx="2"/><path d="M8 10V6a4 4 0 0 1 8 0v4M12 15v3"/>',
  languages:'<path d="M3 5h12M9 2v3M5 5c0 6 4 9 8 11M13 5c0 6-4 9-10 12M14 21l4-11 4 11M15.5 17h5"/>',
  guide:'<path d="M12 5C8 2 4 3 2 4v15c3-1 7-1 10 2 3-3 7-3 10-2V4c-2-1-6-2-10 1ZM12 5v16M5 8h3M5 12h3M16 8h3M16 12h3"/>',
  refresh:'<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6.1 6.1A8 8 0 0 1 20 12M4 12a8 8 0 0 0 13.9 5.9"/>',
  overview:'<rect x="3" y="3" width="7" height="7" rx="1.8"/><rect x="14" y="3" width="7" height="7" rx="1.8"/><rect x="3" y="14" width="7" height="7" rx="1.8"/><path d="M14 17.5h7m-3.5-3.5v7"/>',
  inquiries:'<path d="M8 19H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-6l-5 3v-3Z"/><path d="M14.5 7h-4a2 2 0 0 0 0 4h3a2 2 0 0 1 0 4H9.5M12 5v12"/>',
  orders:'<path d="M8 4H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-3"/><rect x="8" y="2" width="8" height="5" rx="1.5"/><path d="M7 12h10M7 17h6"/>',
  company:'<path d="M10 21H4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4M8 7h2m4 0h.01M8 11h2M8 15h1"/><path d="m17 11 5 2v3c0 3-2 5-5 6-3-1-5-3-5-6v-3l5-2Z"/><path d="m14.5 16 1.5 1.5 3-3"/>',
  organization:'<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M2 21h20M8 9h2m4 0h2M8 13h2m4 0h2M9 21v-4h6v4"/>',
  files:'<path d="M3 10V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v1"/><path d="M4 20h15a1.6 1.6 0 0 0 1.6-1.4l1.1-7.2a1.2 1.2 0 0 0-1.2-1.4H3.4a1.2 1.2 0 0 0-1.2 1.4l.6 7.2A1.6 1.6 0 0 0 4.4 20Z"/>',
  notifications:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4M12 2V1"/>',
  users:'<circle cx="9" cy="7" r="3.5"/><path d="M2.5 21v-3a6.5 6.5 0 0 1 13 0v3M16 3.5a3.5 3.5 0 0 1 0 7M18 14a5 5 0 0 1 3.5 4.8V21"/>',
  products:'<path d="m12 2 9 5v10l-9 5-9-5V7l9-5ZM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v5"/>',
  audit:'<path d="M8 3h11a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H8M8 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3V3M12 8h5M12 12h5M12 16h3"/>',
  mail:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m3 6 9 7 9-7M3 18l5.5-5M21 18l-5.5-5"/>',
  document:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6ZM14 2v6h6M8 13h8M8 17h5"/>',
  execution:'<path d="m12 3 9 4.5v9L12 21l-9-4.5v-9L12 3ZM3 7.5l9 4.5 9-4.5M12 12v9M7.5 5.3l9 4.5v4"/>',
  tasks:'<rect x="3" y="3" width="18" height="18" rx="3"/><path d="m7 9 1.5 1.5L11 8M13.5 9H17M7 15h4M13.5 15H17"/>',
  quoteWaiting:'<path d="M10 21H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9l5 5v3M14 3v6h6M8 8h2M8 12h3"/><circle cx="17" cy="17" r="5"/><path d="M17 14v3l2 1"/>',
  quoteReview:'<path d="M11 21H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9l5 5v3M14 3v6h6M8 8h2M8 12h3M8 16h2"/><path d="m13 17 3 3 6-7"/>',
  contract:'<path d="M11 21H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9l5 5v3M14 3v6h6M8 8h2M8 12h4M8 16h2"/><path d="m13 21 1-4 5.5-5.5a1.4 1.4 0 0 1 2 2L16 19l-3 2ZM18 13l2 2"/>',
  checkCircle:'<circle cx="12" cy="12" r="9"/><path d="m7.5 12 3 3 6-6"/>',
  arrowUpRight:'<path d="M6 18 18 6M7 6h11v11"/>',
  add:'<path d="M12 5v14M5 12h14"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/>',
  settings:'<path d="m9 3 1-1h4l1 3 2 1 3-1 2 4-2 2v2l2 2-2 4-3-1-2 1-1 3h-4l-1-3-2-1-3 1-2-4 2-2v-2L2 9l2-4 3 1 2-1V3Z"/><circle cx="12" cy="12" r="3"/>',
  arrow:'<path d="M5 12h14m-5-5 5 5-5 5"/>',
};
export function icon(name) {
  return `<svg class="ui-icon" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${paths[name] || paths.document}</svg>`;
}
