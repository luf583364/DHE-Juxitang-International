// One 24-unit grid, rounded 1.7-unit strokes. Decorative icons never replace labels.
const paths = {
  overview:'<rect x="3" y="3" width="7" height="8" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="3" y="15" width="7" height="6" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/>',
  inquiries:'<path d="M8 20H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-7l-4 3Z"/><path d="M8 8h8M8 12h5"/>',
  orders:'<path d="M8 4H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2h-3"/><rect x="8" y="2" width="8" height="5" rx="1.5"/><path d="M7 12h10M7 17h6"/>',
  company:'<path d="m12 3 8 3v5c0 4.6-3.4 7.9-8 10-4.6-2.1-8-5.4-8-10V6Z"/><path d="m8.5 11.5 2.4 2.4 4.6-4.7"/>',
  files:'<path d="M3 10V6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v1"/><path d="M4 20h15a1.6 1.6 0 0 0 1.6-1.4l1.1-7.2a1.2 1.2 0 0 0-1.2-1.4H3.4a1.2 1.2 0 0 0-1.2 1.4l.6 7.2A1.6 1.6 0 0 0 4.4 20Z"/>',
  notifications:'<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4M12 2V1"/>',
  users:'<circle cx="9" cy="7" r="3.5"/><path d="M2.5 21v-3a6.5 6.5 0 0 1 13 0v3M16 3.5a3.5 3.5 0 0 1 0 7M18 14a5 5 0 0 1 3.5 4.8V21"/>',
  products:'<path d="m12 2 9 5v10l-9 5-9-5V7l9-5ZM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v5"/>',
  audit:'<path d="M8 3h11a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H8M8 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3V3M12 8h5M12 12h5M12 16h3"/>',
  mail:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m3 6 9 7 9-7M3 18l5.5-5M21 18l-5.5-5"/>',
  document:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6ZM14 2v6h6M8 13h8M8 17h5"/>',
  execution:'<circle cx="12" cy="12" r="9"/><path d="m9 7 7 5-7 5V7Z"/>',
  add:'<path d="M12 5v14M5 12h14"/>',
  arrow:'<path d="M5 12h14m-5-5 5 5-5 5"/>',
};
export function icon(name) {
  return `<svg class="ui-icon" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${paths[name] || paths.document}</svg>`;
}
