// ---- Easy-to-edit settings --------------------------------------------------
// Change periods / counts here; no other file needs to change.
// (A new period needs an i18n key "period.<id>" or it gets an automatic label.)
window.APP_CONFIG = {
  rtlInEnglish: true,            // keep the layout right-to-left in English too
  beginner: {
    periods: [
      { id: "24h", hours: 24 },
      { id: "7d",  hours: 168 },
      { id: "30d", hours: 720 },
    ],
    defaultHours: 24,
    defaultCount: 10,
    maxCount: 500,
  },
  // Your links for the "About us" box in the sidebar.
  // Replace YOUR_USERNAME. Leave a link as "" to hide its button.
  links: {
    github: "https://github.com/YOUR_USERNAME",
    instagram: "https://instagram.com/YOUR_USERNAME",
  },
  pro: {
    presets: [7, 14, 30, 90, 180, 365],   // days; "all" is always added
    defaultDays: 30,
    maxDays: 3650,
  },
};
