declare global {
  /** the folder of the site the dashboard is served from, '' for the top (vite.config.ts) */
  const __FOLDER__: string;
  const __DASHBOARD_VERSION__: string;
}

export {};
