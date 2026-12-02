from rag_service.connectors.wordpress.connector import WordPressConnectorProfile

WORDPRESS_PROFILES = {
    "default": WordPressConnectorProfile(),
}

def get_wordpress_profile(name: str) -> WordPressConnectorProfile:
    """Return a configured WordPress profile by name."""

    try:
        return WORDPRESS_PROFILES[name]
    except KeyError as error:
        available = ", ".join(sorted(WORDPRESS_PROFILES))
        raise ValueError(
            f"Unknown WordPress profile {name!r}. Available profiles: {available}"
        ) from error
