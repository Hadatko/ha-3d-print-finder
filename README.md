# 3D Print Finder

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-%F0%9F%8D%BA-yellow?style=for-the-badge&logo=buy-me-a-coffee)](https://www.buymeacoffee.com/hadatko)

Search several 3D model sites at once, from the Home Assistant sidebar or from any browser on your home network. Tick the sites, type what you need, and get one list of results.

![Search results from three sites in Home Assistant](docs/images/results.png)

- One search over seven sites, with pictures, licences, likes and downloads.
- Each browser remembers its own choice of sites.
- Works on a phone, in light and dark themes, in English, Czech and Slovak.
- [Works without Home Assistant](#use-it-without-home-assistant) too.

- **Open in OrcaSlicer** with one click, from the panel and from the web page. [Details](#open-in-orcaslicer)
- **Print** on a Bambu Lab printer from the web page, through Bambuddy. [Details](#print-from-the-web-page)

A result opens the model on its original site. That is also the place to thank its author with a like or a boost: those belong to your own account there, so this project only takes you to the page and never gives them for you.

## Contents

[Sites](#sites) · [How it works](#how-it-works) · [Install](#install) · [Keys](#keys-for-sites) · [Without Home Assistant](#use-it-without-home-assistant) · [OrcaSlicer](#open-in-orcaslicer) · [Printing](#print-from-the-web-page) · [Update and remove](#update-and-remove) · [Security](#security-and-privacy) · [Limits](#limits) · [Troubleshooting](#troubleshooting) · [Credits](#credits)

## Sites

| Site | What you need | Note |
|---|---|---|
| [Printables](https://www.printables.com) | Nothing | |
| [MakerWorld](https://makerworld.com) | Nothing | |
| [Creality Cloud](https://www.crealitycloud.com) | Nothing | |
| [Sketchfab](https://sketchfab.com) | Nothing | A general 3D site, so not every model is made for printing |
| [Thingiverse](https://www.thingiverse.com) | App Token | May still refuse requests with its bot check |
| [Cults3D](https://cults3d.com) | User name and API key | Not yet confirmed with a real key |
| [MyMiniFactory](https://www.myminifactory.com) | API key | Not yet confirmed with a real key |

Cults3D and MyMiniFactory are built from their official API documentation and tested with stand-in replies. Against the live sites only the refusal of a wrong key was checked. If you have a key, please [say how it went](https://github.com/Hadatko/ha-3d-print-finder/issues).

Thangs is left out. It has no public API, and its bot check refuses programs. This project does not try to get around such checks.

## How it works

```mermaid
flowchart LR
    A[Browser] --> B[Home Assistant<br>with this integration]
    B -- access token --> C[Search service<br>model-search-mcp]
    A2[Browser without<br>Home Assistant] -- HTTPS and password --> W[Caddy<br>optional] --> C
    C --> D[Model sites]
    C -. optional .-> E[Bambuddy] --> F[Bambu Lab printer]
```

- **The integration** adds the sidebar panel and passes searches on. It polls nothing: a request leaves only when you search.
- **The search service** asks the sites and keeps their keys. It runs as a Docker container on any machine at home.

## Install

You need a machine with Docker. For the panel you also need Home Assistant 2026.3 or newer that can reach that machine.

### 1. Search service

```sh
git clone https://github.com/Hadatko/ha-3d-print-finder.git
cd ha-3d-print-finder/deploy
(umask 077; openssl rand -hex 32 > search_token; mkdir state)
sudo chown 1000:1000 search_token state   # the container runs as user 1000
echo "BIND_ADDRESS=192.168.1.10" > .env   # the LAN address of this machine
docker compose up -d --build
```

Use the machine's real address, not `0.0.0.0`. Without `BIND_ADDRESS` the service is reachable only from the machine itself.

### 2. Integration

[![Open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Hadatko&repository=ha-3d-print-finder&category=integration)
[![Add the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ha_3d_print_finder)

1. In [HACS](https://hacs.xyz), add `https://github.com/Hadatko/ha-3d-print-finder` as a custom repository of type *Integration* and download **3D Print Finder**. Without HACS, copy `custom_components/ha_3d_print_finder` to your `config/custom_components`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → 3D Print Finder** and fill in:

| Field | Value |
|---|---|
| Address | `http://192.168.1.10:8190/mcp`, with the address of your machine |
| Access token | The content of `deploy/search_token` |

**3D Print Finder** appears in the sidebar. To change the address later, use **Reconfigure** in the menu of the integration.

## Keys for sites

Thingiverse, Cults3D and MyMiniFactory answer only with a key of your own. When one is missing, the panel says so and takes administrators to the settings:

![The panel says which sites need a key](docs/images/notes.png)

1. Create the key:

   | Site | Where | What to copy |
   |---|---|---|
   | Thingiverse | [thingiverse.com/developers](https://www.thingiverse.com/developers), create an app | App Token |
   | Cults3D | [cults3d.com/en/api/keys](https://cults3d.com/en/api/keys) | API key, and your user name |
   | MyMiniFactory | [myminifactory.com/settings/developer](https://www.myminifactory.com/settings/developer), create an application | API key |

2. Go to **Settings → Devices & services → 3D Print Finder**, click the gear and choose the site.
3. Paste the key. It is tried on the site first, and a wrong one is not saved.
4. Tick the site in the panel.

![Entering a Cults3D key](docs/images/key.png)

The same dialog removes a saved key.

## Use it without Home Assistant

The search service has its own web page, in English. It can also show a model's details and comments, keep a list of saved models, and take the same keys in its settings.

![The web page without Home Assistant](docs/images/web.png)

The page itself has no login, so the optional `web` container puts HTTPS and a password in front of it. After [step 1](#1-search-service), in `deploy`:

```sh
mkdir -m 700 web_data
docker run --rm -it caddy:2.11-alpine caddy hash-password   # asks for a new password
(umask 077; nano web_users)      # one line: your name, a space, and the printed hash
sudo chown 1000:1000 web_data web_users
docker compose --profile web up -d
```

Open `https://192.168.1.10:8191`. The browser warns once about the certificate, because it is issued by your own machine and not by a public authority.

Everyone who knows the password shares the saved models and the keys.

## Open in OrcaSlicer

[OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) has to be installed on the computer where you click, and registered for `orcaslicer://` links. The Linux Flatpak does that by itself. Elsewhere look for *Associate web links to OrcaSlicer* in its preferences.

| Site | Files go to OrcaSlicer |
|---|---|
| MakerWorld | After signing in with your Bambu account on the [web page](#use-it-without-home-assistant), in its settings |
| Thingiverse | After adding the App Token |
| Printables | No. It hands files only to a browser that passed its bot check. Open the model on its website |
| Creality Cloud, Sketchfab, Cults3D, MyMiniFactory | No. They give files only on their websites |

![Choosing a file to open in OrcaSlicer](docs/images/orca.png)

OrcaSlicer downloads the file itself, without your login. It gets an address with a long random part that opens that one file for five minutes.

If the address is HTTPS, OrcaSlicer has to trust its certificate. That is the case for a Home Assistant with a public certificate. With the password gate from this project, add `deploy/web_data/caddy/pki/authorities/local/root.crt` to the trusted certificates of that computer.

## Print from the web page

The web page can slice an STL or 3MF and put it in the queue of a Bambu Lab printer. A separate program, [Bambuddy](https://github.com/maziggy/bambuddy), does the slicing and talks to the printer.

1. Install Bambuddy and its slicer service by [its own guide](https://github.com/maziggy/bambuddy#readme) and add your printer there. Bambuddy needs the printer in **Developer Mode**, which disconnects it from Bambu Cloud and the Bambu Handy app. Decide whether you want that first.
2. In Bambuddy, create an API key that can read status, manage the library and queue prints, and nothing else.
3. On the web page open the settings and enter Bambuddy's address and the key under **Printing**.

![Time and filament are shown before the print is confirmed](docs/images/print.png)

Then **Print** appears next to model files, and **Print a file** at the top takes a file from your computer. You choose the printer, quality and filament, and see the time and the filament needed. Nothing prints until you confirm that the plate is empty.

- It was tested up to Bambuddy's queue. It has **not** been tried with a real printer yet.
- A model with several filaments is only placed in Bambuddy's library. Choose the filaments and print it there.
- Everyone who knows the password of the web page can print. AI assistants connected to the search service cannot.

## Update and remove

Update the service together with the integration. An older service refuses a search that includes a site it does not know.

```sh
git pull
cd deploy && docker compose up -d --build    # add --profile web if you use the web page
```

To remove it, delete the integration in **Settings → Devices & services**, then remove it in HACS and restart Home Assistant. On the Docker machine run `docker compose --profile web down` in `deploy` and delete the folder. That also deletes the saved keys. Revoke the keys on the sites as well.

## Security and privacy

- The access token stays in Home Assistant. The browser never gets it.
- Site keys are kept only by the search service, in a file readable by its user alone. They can be replaced or removed, but not read back.
- Every signed-in Home Assistant user can search and open files in OrcaSlicer. Only administrators can change keys.
- A file address for OrcaSlicer works without a login for five minutes. Whoever gets it in that time can download that one file, and nothing else.
- The Bambuddy key is kept the same way as the site keys.
- Port 8190 is plain HTTP protected by the token, and keys travel over it when you save them. Keep it in your home network and do not forward it to the internet.
- Search words go to the sites you ticked. Preview pictures load from the sites' servers straight into your browser, so those servers see its IP address.
- Both containers run without root, with a read-only file system and no extra privileges.

## Limits

- Printables, MakerWorld and Creality Cloud have no documented public API. The service uses the same interfaces as their websites, so a change on their side can break it.
- MyMiniFactory cannot sort by downloads or filter by price. "Free only" drops paid models after the search, so a page can hold fewer results.
- Keys belong to you, and so do the rules you accepted for them. Read each site's API terms when you create a key.
- Licences are shown as the site reports them. Check the original page before you sell or share anything.

## Troubleshooting

| What you see | What to do |
|---|---|
| The service could not be reached | Check `docker compose ps`, and that `BIND_ADDRESS` is the address you entered |
| The service refused this token | Copy `deploy/search_token` again. Home Assistant asks for the new one by itself |
| It is not the search service | The address has to end with `/mcp` |
| A site needs a key | See [Keys for sites](#keys-for-sites) |
| A site did not let the request through | The site's bot check. Try later, or untick it |
| OrcaSlicer does not open | It has to be installed on the same computer and registered for `orcaslicer://` links |
| OrcaSlicer opens but the download fails | It has to reach the same address as your browser and trust its certificate |
| The search service is too old for this | [Update](#update-and-remove) it |

Before you open an [issue](https://github.com/Hadatko/ha-3d-print-finder/issues), download the diagnostics from the menu of the integration. They hold no address, token, key or account name.

## Roadmap

- [x] Search in Home Assistant and in a plain browser
- [x] Open a model in OrcaSlicer
- [x] Slice and print from the web page through Bambuddy
- [ ] Try it with a real printer
- [ ] Print from the Home Assistant panel, for administrators

## Credits

- **[model-search-mcp](https://github.com/AdamCoulterOz/model-search-mcp)** by Adam Coulter (MIT) does all the searching, and the web page is its work too. This project runs a [fork](https://github.com/Hadatko/model-search-mcp/tree/add-cults3d-myminifactory) that adds Creality Cloud, Sketchfab, Cults3D, MyMiniFactory, the saving of keys, opening in OrcaSlicer and printing. The first two are [offered to the original](https://github.com/AdamCoulterOz/model-search-mcp/pull/5).
- **[Caddy](https://github.com/caddyserver/caddy)** (Apache 2.0) guards the web page.
- **[Bambuddy](https://github.com/maziggy/bambuddy)** (AGPL 3.0) slices the models and runs the printers. It is a separate program, used over its API; no code from it is included. Its slicer service is based on [orca-slicer-api](https://github.com/AFKFelix/orca-slicer-api) by AFKFelix (AGPL 3.0).
- **[OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer)** (AGPL 3.0) opens the models, and its link format is used here.
- **[Home Assistant](https://www.home-assistant.io)** (Apache 2.0) is the home of the panel.

The models and pictures in the screenshots belong to their authors, who are named on the cards. This project is not affiliated with any of the model sites.

## Development

```sh
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements-test.txt
pytest && ruff check . && ruff format --check .
```

## License

[MIT](LICENSE)
