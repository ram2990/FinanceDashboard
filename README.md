# Bharaniram Finance Dashboard

A single-page personal finance dashboard (`index.html`), hosted on GitHub Pages.

**No personal data lives in this repository.** Holdings and settings stay in your browser; spending and investment data is read from `finance-data.json` in your OneDrive after you sign in with Microsoft.

## Modules
- **Investment Dashboard** – family holdings, XIRR, goals, allocation targets.
- **Spend Analyser** – spending from bank and card statements, loaded from OneDrive.
- **finance-data.json in the Investment Dashboard** (V1.9.5) – Open existing file or Restore now recognise the email sync file and import its holdings (new rows added, existing ones get updated value and units). The file is never linked for auto-save, so it is not overwritten.
- **V1.10.0** – Overview shows investments, this month's spend, rental and farm net and last sync; one Load data button fills the whole app; Spend Analyser review queue with merchant rules and monthly budgets; upcoming money for the next 90 days; data freshness banner; Settings & backups page with a one-file backup of everything.
- Rental and Farm accounts.

V1.9.6 removed the analytical tools (Portfolio, Stock, Mutual Fund, REIT/InvIT and Chit analysers), the Growth vs Spending page, and the daily market-data job. Data saved earlier in the browser is left untouched.

## Microsoft sign-in (one-time setup)
1. In Microsoft Entra › App registrations, create a registration for *Personal Microsoft accounts only*.
2. Add a **Single-page application** redirect URI equal to this site's address, e.g. `https://ram2990.github.io/FinanceDashboard/`.
3. Paste the Application (client) ID into the dashboard's *OneDrive connection* panel and sign in. The app only asks to read files.
