// Line icons for templates (24px grid, stroked with currentColor).
const P = (d) => `<path d="${d}"/>`;
export const TEMPLATE_ICONS = {
  "drama-reunion": P("M12 20s-7.500-4.500-7.500-10.200A4 4 0 0 1 12 7.500a4 4 0 0 1 7.500 2.300C19.500 15.500 12 20 12 20zM12 7.500l-1.500 3 3 2-1.500 3"),
  "drama-office": `<rect x="3.5" y="8" width="17" height="11.5" rx="1.5"/>` + P("M9 8V5.500h6V8M3.500 13h17M12 12v2.500"),
  "drama-suspense": P("M20 14.500A8 8 0 1 1 10.500 4 6.500 6.500 0 0 0 20 14.500zM15 6.500h.01M18.500 9h.01"),
  "drama-family": P("M4 11h16c0 5-3.500 8-8 8s-8-3-8-8zM9 8c-1-1.500 1-2.500 0-4M13 8c-1-1.500 1-2.500 0-4M8 21h8"),
  "drama-comedy": `<circle cx="12" cy="12" r="8.500"/>` + P("M7.500 13c1 3 2.500 4.500 4.500 4.500s3.500-1.500 4.500-4.500zM8 9.500c.500-1 1.500-1 2 0M14 9.500c.500-1 1.500-1 2 0"),
  "drama-costume": P("M4 9c4-1 6-4 8-5 2 1 4 4 8 5M6 9v10M18 9v10M4 19h16M9.500 19v-6h5v6"),
  "product-launch": P("M12 3c3 2 5 5.5 5 9.5L15 15H9l-2-2.5C7 8.5 9 5 12 3z") + `<circle cx="12" cy="9.5" r="1.6"/>` +
    P("M9 15l-2.5 3.5L9 18M15 15l2.5 3.5L15 18M11 18.5c0 1.5.5 2.5 1 2.5s1-1 1-2.5"),
  "app-demo": `<rect x="7" y="2.5" width="10" height="19" rx="2"/>` + P("M11 18.5h2") + `<circle cx="12" cy="10" r="2.2"/>` + P("M9 6h6"),
  "promo": P("M3.5 12.5V4.5h8l9 9-8 8z") + `<circle cx="8" cy="8.5" r="1.3"/>` + P("M10.5 15.5l4-4"),
  "brand-story": P("M12 6.5C10 5 7 4.5 3.5 5v13c3.5-.5 6.5 0 8.5 1.5 2-1.5 5-2 8.5-1.5V5C17 4.5 14 5 12 6.5zM12 6.5v13"),
  "science": `<ellipse cx="12" cy="12" rx="9" ry="3.6"/><ellipse cx="12" cy="12" rx="9" ry="3.6" transform="rotate(60 12 12)"/>` +
    `<ellipse cx="12" cy="12" rx="9" ry="3.6" transform="rotate(120 12 12)"/><circle cx="12" cy="12" r="1.2"/>`,
  "kids": `<ellipse cx="12" cy="9" rx="5" ry="6"/>` + P("M11 15h2l-1 1.2zM12 16.2c-1 1.3 1 2.3 0 3.6s0 1.7 0 1.7M9.5 7c.4-1.2 1.2-2 2.2-2.3"),
  "history": P("M4 9l8-5 8 5M5 9h14M6.5 9v8M10 9v8M14 9v8M17.5 9v8M5 17h14M4 20h16"),
  "tutorial": P("M4 6.5l1.5 1.5L8 5.5M11 7h9M4 12.5l1.5 1.5L8 11.5M11 13h9M4 18.5l1.5 1.5L8 17.5M11 19h9"),
  "annual-report": P("M4 20h16M6.5 20v-5M10.5 20v-8M14.5 20v-6M18.5 20v-10M5 11l4-4 3 3 6-6M15 4h3v3"),
  "data-insight": `<circle cx="10.5" cy="10.5" r="6.5"/>` + P("M15.3 15.3L20.5 20.5M8 13v-2M10.5 13V8M13 13v-3"),
  "news-brief": `<rect x="3.5" y="5" width="14" height="14.5" rx="1.5"/>` + P("M17.5 9h3v8.5a2 2 0 0 1-2 2h-1M7 9h7M7 12.5h7M7 16h4"),
  "knowledge-card": P("M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3zM12 7v3.5"),
  "quote": P("M10 7H6.5A1.5 1.5 0 0 0 5 8.5V12h5zM10 12c0 3-1.5 5-4.5 5.5M19 7h-3.5A1.5 1.5 0 0 0 14 8.5V12h5zM19 12c0 3-1.5 5-4.5 5.5"),
  "company-intro": `<rect x="5" y="3.5" width="10" height="17"/>` + P("M15 9h4v11.5M8 7.5h1M11 7.5h1M8 11h1M11 11h1M8 14.5h1M11 14.5h1M9 20.5v-3h2v3M3.5 20.5h17"),
  "recruiting": `<circle cx="9.5" cy="8" r="3.5"/>` + P("M3.5 20c.5-3.5 3-5.5 6-5.5s5.5 2 6 5.5M18.5 8v6M15.5 11h6"),
  "event-invite": P("M4 7.5h16v3a1.5 1.5 0 0 0 0 3v3H4v-3a1.5 1.5 0 0 0 0-3zM14.5 8v1.5M14.5 11.25v1.5M14.5 14.5V16"),
  "festival": P("M12 3v2.5M8 6.5h8M8 16.5h8M12 17v3.5M10.5 21h3") + `<ellipse cx="12" cy="11.5" rx="6.5" ry="5"/>` +
    P("M12 6.5c-2 2.5-2 7.5 0 10M12 6.5c2 2.5 2 7.5 0 10"),
  "travel-guide": P("M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16M15 5v16"),
  "restaurant-menu": P("M4 3v6c0 3 6 3 6 0V3M7 3v18M18 3c-4 4-4 9 0 9h2V3h-2v18"),
  "real-estate": P("M3 11l9-8 9 8M5 10v11h14V10M10 21v-7h4v7"),
  "course-promo": P("M2 8l10-5 10 5-10 5zM6 10v7c4 3 8 3 12 0v-7M22 8v8"),
  "product-compare": P("M12 3v18M4 7h4M6 5l2 2-2 2M16 17h4M18 15l2 2-2 2") +
    `<rect x="3" y="13" width="6" height="7" rx="1"/><rect x="15" y="4" width="6" height="7" rx="1"/>`,
  "customer-case": P("M8 5V3h8v2M4 8h16v13H4zM8 12h8M8 16h5") + `<rect x="8" y="5" width="8" height="4" rx="1"/>`,
  "onboarding": `<circle cx="8" cy="7" r="3"/>` + P("M2 20v-3a6 6 0 0 1 12 0v3M16 9l3 3-3 3M14 12h8"),
  "project-pitch": P("M3 4h18M5 4v12h14V4M12 16v5M8 21h8M8 12l3-3 3 2 3-4"),
  "how-it-works": `<rect x="8" y="8" width="8" height="8" rx="1"/>` + P("M9 3v5M15 3v5M9 16v5M15 16v5M3 9h5M3 15h5M16 9h5M16 15h5"),
  "safety-training": P("M12 3l8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6zM8 12l3 3 5-6"),
  "public-service": P("M20 3C7 2 3 7 5 14c2 7 15 5 15-11zM3 21L15 9M8 16v-5M8 16h5"),
  "recipe": P("M4 11h16c0 6-3 9-8 9s-8-3-8-9zM2 11h20M8 7V3M12 7V2M16 7V3"),
  "fitness": `<circle cx="12" cy="4" r="2"/>` + P("M12 7v7M5 8l7 2 7-2M12 14l-5 7M12 14l5 7"),
  "book-summary": P("M4 4h13a2 2 0 0 1 2 2v15H6a2 2 0 0 1-2-2zM4 17h15M9 4v8l3-2 3 2V4"),
  "bedtime-story": P("M17 3a8 8 0 1 0 4 13A9 9 0 0 1 17 3zM6 3v4M4 5h4"),
  "wedding-invite": P("M3 8l9 7 9-7M3 8v13h18V8M12 10C3 4 8 1 12 5c4-4 9-1 0 5z"),
  "real-product": `<circle cx="12" cy="14" r="7"/>` + P("M12 10v4l3 2M10 4h4M12 4v3"),
  "real-coffee": P("M5 9h12v6a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5zM17 11h2a2 2 0 0 1 0 5h-2M9 3v3M13 3v3"),
  "real-interior": P("M4 12V9a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v3M3 12h3v4h12v-4h3v7H3zM6 19v2M18 19v2"),
  "real-tea": P("M5 10h12c0 6-2 9-6 9s-6-3-6-9zM17 12c4-1 4 4-1 4M3 21h16M9 4c-1 2 1 2 0 4M13 4c-1 2 1 2 0 4"),
  "real-dessert": P("M3 13l18-5v11H3zM3 16h18M14 6a2 2 0 1 1 4 0"),
  "real-nature": P("M2 20l7-12 4 7 2-3 7 8zM17 7a2 2 0 1 0 0-.1"),
  "real-moon": `<circle cx="12" cy="12" r="9"/><circle cx="9" cy="9" r="2"/><circle cx="15" cy="14" r="2.5"/><circle cx="9" cy="16" r="1"/>`,
  "real-voyage": P("M3 16h18l-3 4H6zM11 3v13M11 4c5 2 6 6 6 9h-6M9 7c-3 2-4 4-4 6h4"),
};
const FALLBACK = P("M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z");
export const templateIcon = (id, size = 22) =>
  `<svg class="ticon-svg" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${TEMPLATE_ICONS[id] || FALLBACK}</svg>`;
