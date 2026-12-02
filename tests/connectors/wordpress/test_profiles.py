import pytest

from rag_service.connectors.wordpress.connector import WordPressConnectorProfile
from rag_service.profiles.wordpress import WORDPRESS_PROFILES, get_wordpress_profile


def test_default_is_the_only_built_in_profile() -> None:
    assert set(WORDPRESS_PROFILES) == {"default"}
    assert get_wordpress_profile("default") == WordPressConnectorProfile()


def test_removed_profile_is_not_available() -> None:
    with pytest.raises(
        ValueError,
        match="Unknown WordPress profile 'doc_landscape'. Available profiles: default",
    ):
        get_wordpress_profile("doc_landscape")


def test_custom_profiles_can_be_registered(monkeypatch: pytest.MonkeyPatch) -> None:
    profile = WordPressConnectorProfile(
        preserved_block_classes=frozenset({"custom-block"}),
        excluded_section_headings=frozenset({"Related links"}),
    )
    monkeypatch.setitem(WORDPRESS_PROFILES, "custom_test", profile)
    assert get_wordpress_profile("custom_test") is profile
