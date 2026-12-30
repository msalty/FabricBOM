# FabricBOM

**Build Bills of Materials for Fortinet deployments, in your browser.**

![License](https://img.shields.io/badge/license-AGPL--3.0-green) ![PWA](https://img.shields.io/badge/PWA-installable-purple) ![Offline](https://img.shields.io/badge/works-offline-brightgreen)

**[Open FabricBOM](https://msalty.github.io/FabricBOM/)** · [Help](https://msalty.github.io/FabricBOM/docs/help-faq.html) · [Report a problem](https://github.com/msalty/FabricBOM/issues)

![The Current BOM page with an example BOM](docs/screenshots/fabricbom-screenshot-demobom.jpg)

FabricBOM has step-by-step pages for more than 40 Fortinet products. Pick the options you need, combine products into one BOM, and export it to Excel, CSV or PDF. There's nothing to install and no account.

> FabricBOM isn't an official Fortinet product. Always check a BOM against Fortinet's [ordering guides](https://docs.fortinet.com/ordering-guides) before you order.

## Features

### Building a BOM

- **Product pages** built from Fortinet's ordering guides, each with a link to its guide.
- **Add part numbers** directly: search your price list, paste a list, or type them in.
- **Sections** to group products by site, phase or option.
- **Line item types**: Required, Mandatory, Optional, Included, Excluded and Attention. The total can be shown with and without optional items.
- **One license term for the whole BOM**: co-term, 1, 3 or 5 years.
- **Quick editing**: change quantities and notes in place, drag to reorder, copy and paste, and undo.

### Prices

- **Use your own price list.** Add Fortinet's price list (XLSX or CSV) to see list prices and totals. FabricBOM doesn't come with prices.
- **Price history.** Keep several price lists to see what changed for a part number or for the whole BOM.
- **Part number checks.** Part numbers that aren't in the price list are marked, and subscriptions only move to terms that are actually sold.
- **Pricing & Quotes.** Apply partner discounts to a BOM or one section, and export the quote for Salesforce CPQ.

### Saving and sharing

- **Saved BOMs** keep earlier saves, so you can go back.
- **Export** to Excel, CSV or PDF, copy as a table, or copy a link that contains the whole BOM.
- **Reopen exports.** Excel files from FabricBOM open again as full projects, even after you edit them in Excel. Any spreadsheet with a Part Number column works too.
- **Read-only BOMs**, with an optional password that encrypts the customer, opportunity ID and scope notes.
- **Backup and restore** of everything, in one file.

### Works anywhere

- Runs on computers, phones and tablets, and works offline after the first visit.
- Installs as an app from the browser on desktop, iOS and Android.
- [Plugins](plugins/PLUGIN_SPEC.md) can add your own tools to the sidebar.

## Privacy

BOMs, price lists and discount rates stay in your browser and aren't sent to a server. That also means they don't sync between devices, and clearing the browser's site data deletes them. Use **Settings ▸ Backup** to keep a copy.

## Supported products

Grouped the same way as Fortinet's [ordering guides page](https://docs.fortinet.com/ordering-guides).

| Category | Products |
|---|---|
| Firewall & Platform | FortiGate (FGT), FortiGate-VM, FortiGate-as-a-Service (FGaaS), FortiProxy |
| LAN & Wireless | FortiAP (FAP), FortiExtender (FEX), FortiNAC, FortiPresence, FortiSwitch (FSW) |
| SASE | FortiSASE, FortiSASE Sovereign |
| SOC Platform | FortiAnalyzer (FAZ), FortiSIEM, FortiSOAR, FortiSOC |
| Single Security Agent | FortiClient (FCT), FortiDLP, FortiEDR, FortiEndpoint |
| Cloud Security | FortiADC (FAD), FortiAIGate, FortiAppSec Cloud, FortiCASB, FortiCNAPP, FortiDDoS, FortiWeb (FWB) |
| Email & Workspace Security | FortiMail (FML), FortiMail Workspace |
| Active Adversary | FortiDeceptor (FDC), FortiNDR, FortiSandbox (FSA) |
| Identity | FortiAuthenticator (FAC), FortiPAM |
| Central Management | FortiManager (FMG) |
| Operations | FortiAIOps, FortiMonitor |
| Cyber Assurance | FortiRecon, FortiSAT |
| Licensing | FortiFlex |
| Connected Devices | FortiCamera and FortiRecorder |
| Managed Services | SOCaaS |

Anything else can be added by part number.

## Run it yourself

FabricBOM is plain HTML, CSS and JavaScript, with no build step. It needs a web server, because the product list doesn't load when `index.html` is opened as a file.

```bash
git clone https://github.com/msalty/FabricBOM.git
```

```bash
cd FabricBOM
```

```bash
python3 -m http.server 8080
```

Then open http://localhost:8080.

## How it's put together

```
FabricBOM/
├── index.html              # The app: sidebar, BOM, saved BOMs, settings, import and export
├── products/               # One self-contained page per product, plus price list search and quotes
├── docs/help-faq.html      # The Help page
├── plugins/                # Plugin spec and an example
├── forti-icons/            # Product icons
├── js/xlsx.mini.min.js     # SheetJS, for Excel files
├── sw.js                   # Service worker, for offline use
├── NOTICE.md               # Copyright and third-party notices
├── TRADEMARKS.md           # Who can use the FabricBOM name and logo
├── llms.txt                # Notes on the code for AI tools
└── tools/ordering-guides/  # Checks product pages against Fortinet's current guides
```

- Product pages load in an iframe and send their line items to `index.html` with `postMessage`.
- Subscription part numbers are stored with a `-DD` ending. The app swaps in `-12`, `-36` or `-60` for the BOM's term.
- After changing any file the app serves, raise `VERSION` in `sw.js`. Otherwise installed copies keep the old one.
- A new product page needs an entry in `CATALOG` in `index.html`, in the file list in `sw.js`, and in `tools/ordering-guides/guides.json`.

Every Monday, a GitHub workflow compares the product pages with Fortinet's current ordering guides and opens an issue if any have fallen behind. See [tools/ordering-guides](tools/ordering-guides/README.md).

## License

FabricBOM's code is under the [GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only). You can use, change and share it. If you distribute a modified version, or let people use one over a network, you have to offer them its source code under the same license.

The FabricBOM name and logo aren't covered by the license. Public versions with changes need a different name: see the [trademark policy](TRADEMARKS.md).

Third-party parts, including SheetJS and Fortinet's icons, keep their own terms: see the [notices](NOTICE.md). Versions published earlier under the MIT license stay under MIT.
