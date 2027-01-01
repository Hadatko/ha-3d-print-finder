# 3D Print Finder for Home Assistant

Search several 3D model sites at once from the Home Assistant sidebar. Tick the sites, type what you need, and get one list of results.

| Site | Works |
|---|---|
| [Printables](https://www.printables.com) | Right away |
| [MakerWorld](https://makerworld.com) | Right away |
| [Creality Cloud](https://www.crealitycloud.com) | Right away |
| [Sketchfab](https://sketchfab.com) | Right away. A general 3D site, so not every model is made for printing. |
| [Thingiverse](https://www.thingiverse.com) | After you add a token, see [below](#thingiverse) |

A result opens the model on its original site. The panel is in English, Czech and Slovak.

## How it works

```
browser ── Home Assistant (this integration) ── model-search-mcp ── model sites
```

- **This integration** adds the sidebar panel and passes searches on.
- **[model-search-mcp](https://github.com/AdamCoulterOz/model-search-mcp)** by Adam Coulter does the searching. It runs as a separate container at a pinned version. Until [Creality Cloud and Sketchfab](https://github.com/AdamCoulterOz/model-search-mcp/pull/5) are in the original, that version comes from a [fork](https://github.com/Hadatko/model-search-mcp/tree/add-sketchfab-creality-cloud).

## Roadmap

- [x] Search in the sidebar
- [ ] Send a model to [Bambuddy](https://github.com/maziggy/bambuddy)
- [ ] Slice, preview, and print after confirmation

## Install

You need Home Assistant 2026.3 or newer and a machine with Docker that Home Assistant can reach.

### 1. Search service

```sh
git clone https://github.com/Hadatko/ha-3d-print-finder.git
cd ha-3d-print-finder/deploy
(umask 077; openssl rand -hex 32 > search_token; mkdir state)
sudo chown 1000:1000 search_token state   # the container runs as user 1000
echo "BIND_ADDRESS=192.168.1.10" > .env   # the LAN address of this machine
docker compose up -d --build
```

Without `BIND_ADDRESS` the service listens only on `127.0.0.1`.

### 2. Integration

1. In [HACS](https://hacs.xyz), add `https://github.com/Hadatko/ha-3d-print-finder` as a custom repository of type *Integration* and install **3D Print Finder**. Without HACS, copy `custom_components/ha_3d_print_finder` to your `config/custom_components`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → 3D Print Finder**.
4. Enter `http://<address of the machine>:8190/mcp` and the content of `search_token`.

### Update

```sh
git pull
cd deploy && docker compose up -d --build
```

Update the service together with the integration. An older service refuses a search that includes a site it does not know.

### Thingiverse

Thingiverse needs a token from a [Thingiverse developer app](https://www.thingiverse.com/developers). The search service has its own sign-in page for it, which is reachable only from the machine it runs on. Open it through an SSH tunnel:

```sh
ssh -L 8191:127.0.0.1:8191 user@192.168.1.10
```

Then open <http://127.0.0.1:8191>, go to settings and paste the **App Token**. Thingiverse can still refuse requests with its bot check. The service does not try to get around that, and the panel tells you when it happens.

## Security and privacy

- The access token stays in Home Assistant. The browser never gets it.
- Every signed-in Home Assistant user can search.
- Port 8190 is plain HTTP protected by the token. Keep it in your home network, and do not forward it to the internet.
- Port 8191 has **no login**. Do not publish it beyond `127.0.0.1`.
- Search words go to the sites you ticked. Preview pictures load from the sites' servers straight into your browser, so those servers see its IP address.

## Limits

- MakerWorld, Printables and Creality Cloud have no documented public API. The search service uses the same interfaces as their websites, so a change on their side can break it.
- Licences are shown as the site reports them. Check the original page before you sell or share anything.

## Development

```sh
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements-test.txt
pytest && ruff check . && ruff format --check .
```

## License

[MIT](LICENSE). model-search-mcp is a separate project, also under MIT.
