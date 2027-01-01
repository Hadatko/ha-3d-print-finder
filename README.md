<div align="center">

<img src="custom_components/ha_3d_print_finder/brand/icon@2x.png" width="96" alt="">

# 3D Print Finder

**Search seven 3D model sites at once, in Home Assistant or in any browser.**

<a href="https://www.buymeacoffee.com/hadatko"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" height="48" alt="Buy me a coffee"></a>

</div>

<table>
  <tr>
    <th width="50%">In Home Assistant</th>
    <th width="50%">Without Home Assistant</th>
  </tr>
  <tr>
    <td><img src="docs/images/results.png" alt="Search results in the Home Assistant panel"></td>
    <td><img src="docs/images/web.png" alt="The same search on the web page"></td>
  </tr>
  <tr>
    <td><img src="docs/images/results-dark.png" alt="The Home Assistant panel in a dark theme"></td>
    <td><img src="docs/images/web-dark.png" alt="The web page in a dark theme"></td>
  </tr>
</table>

- **One search, one list.** Pictures, licences, likes and downloads from all the sites you tick.
- **Filters.** Choose the sites, show free models only, and sort by best match, popularity or date. Your choice is remembered.
- **Open in OrcaSlicer** with one click.
- **Print on a Bambu Lab printer** from the web page, through Bambuddy.
- **Phone and computer**, light and dark. The panel speaks English, Czech and Slovak.

Every result links to its original page. If you like a model, thank its author there with a like or a boost.

<br>

## Sites

| Site | To search you need | Opens in OrcaSlicer |
|:--|:--|:--|
| [Printables](https://www.printables.com) | – | – |
| [MakerWorld](https://makerworld.com) | – | ✓ after signing in |
| [Creality Cloud](https://www.crealitycloud.com) | – | – |
| [Sketchfab](https://sketchfab.com) | – | – |
| [Thingiverse](https://www.thingiverse.com) | your own key | ✓ |
| [Cults3D](https://cults3d.com) | your own key | – |
| [MyMiniFactory](https://www.myminifactory.com) | your own key | – |

Sites without ✓ give files only on their own website.

> [!NOTE]
> Thingiverse, Cults3D and MyMiniFactory have not been tried with a real key yet. If you have one, please [say how it went](https://github.com/Hadatko/ha-3d-print-finder/issues).

<br>

## Install

The search runs in a small Docker container on any machine at home. Home Assistant and the web page both use it.

### Step 1: the search service

```sh
git clone https://github.com/Hadatko/ha-3d-print-finder.git
cd ha-3d-print-finder/deploy
(umask 077; openssl rand -hex 32 > search_token; mkdir state)
sudo chown 1000:1000 search_token state
echo "BIND_ADDRESS=192.168.1.10" > .env
docker compose up -d --build
```

Replace `192.168.1.10` with the address of that machine. Do not use `0.0.0.0`.

### Step 2, with Home Assistant

You need Home Assistant 2026.3 or newer.

1. Add this repository to [HACS](https://hacs.xyz) and download **3D Print Finder**.

   [![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Hadatko&repository=ha-3d-print-finder&category=integration)

2. Restart Home Assistant and add the integration.

   [![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ha_3d_print_finder)

3. Enter the address `http://192.168.1.10:8190/mcp` and the access token, which is the content of `deploy/search_token`.

**3D Print Finder** is now in the sidebar.

### Step 2, without Home Assistant

The web page has no login of its own, so this puts HTTPS and a password in front of it. Run it in `deploy`:

```sh
mkdir -m 700 web_data
docker run --rm -it caddy:2.11-alpine caddy hash-password
(umask 077; nano web_users)
sudo chown 1000:1000 web_data web_users
docker compose --profile web up -d
```

The second command asks for a new password and prints its hash. Put one line into `web_users`: your name, a space, and the hash.

Then open `https://192.168.1.10:8191`. The browser warns once, because the certificate comes from your own machine.

<br>

## Add a key for a site

| Site | Where to create it |
|:--|:--|
| Thingiverse | [thingiverse.com/developers](https://www.thingiverse.com/developers), copy the *App Token* |
| Cults3D | [cults3d.com/en/api/keys](https://cults3d.com/en/api/keys), you also need your user name |
| MyMiniFactory | [myminifactory.com/settings/developer](https://www.myminifactory.com/settings/developer) |

- **Home Assistant:** Settings → Devices & services → 3D Print Finder → the gear. Only administrators can do it.
- **Web page:** the gear at the top.

The key is tried on the site first. A wrong one is not saved.

<br>

## Open in OrcaSlicer and print

<table>
  <tr>
    <th width="50%">Open in OrcaSlicer</th>
    <th width="50%">Print from the web page</th>
  </tr>
  <tr>
    <td><img src="docs/images/orca.png" alt="Choosing a file to open in OrcaSlicer"></td>
    <td><img src="docs/images/print.png" alt="Time and filament are shown before the print is confirmed"></td>
  </tr>
</table>

### OrcaSlicer

Install [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) on the computer where you click. If nothing opens, look for *Associate web links to OrcaSlicer* in its preferences.

For MakerWorld, sign in with your Bambu account in the settings of the web page.

### Printing

Slicing and the printer are handled by [Bambuddy](https://github.com/maziggy/bambuddy), a separate program.

1. Install Bambuddy with its slicer service by [its guide](https://github.com/maziggy/bambuddy#readme) and add your printer.
2. Create an API key in Bambuddy that can read status, manage the library and queue prints.
3. Enter Bambuddy's address and the key in the settings of the web page, under **Printing**.

You choose the printer, quality and filament, and see the time first. Nothing prints until you confirm that the plate is empty.

> [!IMPORTANT]
> Bambuddy needs the printer in **Developer Mode**, which disconnects it from Bambu Cloud and the Bambu Handy app.

> [!NOTE]
> Printing was tested up to Bambuddy's queue, not yet with a real printer. Models with several filaments have to be finished in Bambuddy.

<br>

## More

<details>
<summary><b>Update and remove</b></summary>

<br>

Update the service together with the integration:

```sh
git pull
cd deploy && docker compose up -d --build
```

Add `--profile web` if you use the web page.

To remove everything:

1. Delete the integration in Home Assistant, remove it in HACS and restart.
2. Run `docker compose --profile web down` in `deploy` and delete the folder. That deletes the saved keys too.
3. Revoke the keys on the sites.

</details>

<details>
<summary><b>When the sites are asked</b></summary>

<br>

Only when you search, load more results, change a filter, or open a model's files. Nothing runs in the background and nothing is refreshed on a schedule, so results are as fresh as your last search.

</details>

<details>
<summary><b>Security and privacy</b></summary>

<br>

- Keys stay in the search service, in a file only it can read. They can be replaced or removed, but not read back.
- The access token stays in Home Assistant. The browser never gets it.
- Every signed-in Home Assistant user can search and open files. Only administrators can change keys.
- Everyone who knows the web page's password shares its saved models and keys, and can print.
- AI assistants connected to the search service cannot print.
- OrcaSlicer gets a random address that opens one file for five minutes. Whoever has it in that time can download that file.
- Port 8190 is plain HTTP protected by the token. Keep it at home and do not forward it to the internet.
- The sites you tick see your search words. Their picture servers see your browser's IP address.
- The containers run without root, with a read-only file system.

</details>

<details>
<summary><b>Limits</b></summary>

<br>

- Printables, MakerWorld and Creality Cloud have no documented public API. The service uses the same interfaces as their websites, so a change on their side can break it.
- Bot checks are respected, not bypassed. That is why Thangs is missing and Printables does not give files.
- MakerWorld and Creality Cloud cannot be sorted. Their results keep the order of the site.
- MyMiniFactory cannot filter by price. Paid models are dropped after the search, so a page can be shorter.
- Read each site's API terms when you create a key.
- Licences are shown as the site reports them. Check the original page before you sell or share anything.

</details>

<details>
<summary><b>Troubleshooting</b></summary>

<br>

| What you see | What to do |
|:--|:--|
| The service could not be reached | Run `docker compose ps` and check `BIND_ADDRESS` |
| The service refused this token | Copy `deploy/search_token` again |
| It is not the search service | The address has to end with `/mcp` |
| A site did not let the request through | It is the site's bot check. Try later |
| The search service is too old for this | Update it |
| OrcaSlicer opens but the download fails | It has to reach the same address as your browser and trust its certificate. For the web page, add `deploy/web_data/caddy/pki/authorities/local/root.crt` to the trusted certificates |

Before you open an [issue](https://github.com/Hadatko/ha-3d-print-finder/issues), download the diagnostics from the menu of the integration. They hold no address, key or account name.

</details>

<details>
<summary><b>Development</b></summary>

<br>

```sh
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements-test.txt
pytest && ruff check . && ruff format --check .
```

Still to do: a test with a real printer, and printing from the Home Assistant panel.

</details>

<br>

## Credits

This project stands on the work of others:

- **[model-search-mcp](https://github.com/AdamCoulterOz/model-search-mcp)** by Adam Coulter (MIT) does the searching, and the web page is its work too. A [fork](https://github.com/Hadatko/model-search-mcp/tree/add-cults3d-myminifactory) is used here, with four more sites, keys, OrcaSlicer and printing. Two of the sites are [offered to the original](https://github.com/AdamCoulterOz/model-search-mcp/pull/5).
- **[Bambuddy](https://github.com/maziggy/bambuddy)** by maziggy (AGPL 3.0) slices and prints. Its slicer service is based on [orca-slicer-api](https://github.com/AFKFelix/orca-slicer-api) by AFKFelix (AGPL 3.0).
- **[OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer)** (AGPL 3.0) opens the models.
- **[Caddy](https://github.com/caddyserver/caddy)** (Apache 2.0) guards the web page.
- **[Home Assistant](https://www.home-assistant.io)** (Apache 2.0) is the home of the panel.

Models and pictures in the screenshots belong to the authors named on them. This project is not affiliated with any of the sites.

[MIT license](LICENSE)
