"""Constants for 3D Print Finder."""

from typing import Final

DOMAIN: Final = "ha_3d_print_finder"

# Site id -> hosts its model pages live on. The search service is a separate
# program, so links it returns are checked against this before the browser
# gets them; anything else (javascript:, another host) is dropped.
SITE_HOSTS: Final[dict[str, frozenset[str]]] = {
    "printables": frozenset({"printables.com", "www.printables.com"}),
    "makerworld": frozenset({"makerworld.com", "www.makerworld.com"}),
    "thingiverse": frozenset({"thingiverse.com", "www.thingiverse.com"}),
    "crealitycloud": frozenset({"crealitycloud.com", "www.crealitycloud.com"}),
    "sketchfab": frozenset({"sketchfab.com", "www.sketchfab.com"}),
    "cults3d": frozenset({"cults3d.com", "www.cults3d.com"}),
    "myminifactory": frozenset({"myminifactory.com", "www.myminifactory.com"}),
}

# Sites that answer only with the person's own key -> page where they get it.
# Keys are kept by the search service, never by Home Assistant.
KEY_SITES: Final[dict[str, str]] = {
    "thingiverse": "https://www.thingiverse.com/developers",
    "cults3d": "https://cults3d.com/en/api/keys",
    "myminifactory": "https://www.myminifactory.com/settings/developer",
}
# The key of these sites works only together with the account's user name.
KEY_SITES_WITH_USER: Final = frozenset({"cults3d"})

# Sites that hand model files to another program, once an administrator has
# signed in or added a key. The others give files only on their own website.
FILE_SITES: Final = ("makerworld", "thingiverse")

# The first one is the default.
SORT_ORDERS: Final = ("relevance", "popular", "newest")

# Results per site, not per page: seven sites give up to 84 cards.
RESULTS_PER_SITE: Final = 12

MAX_QUERY_LENGTH: Final = 200
MAX_ID_LENGTH: Final = 100
# Cursors hold one short offset per site. This only stops absurd input.
MAX_CURSOR_LENGTH: Final = 2000
