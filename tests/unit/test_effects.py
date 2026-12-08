import pytest

from py_mixxx._effects import effect_key, read_effect_names

EFFECTS_XML = """\
<?xml version='1.0' encoding='utf-8'?>
<MixxxEffects schemaVersion="0">
 <ChainPresetList>
  <ChainPresetName>Filter Echo</ChainPresetName>
 </ChainPresetList>
 <VisibleEffects>
  <Effect>
   <Id>org.mixxx.effects.whitenoise</Id>
   <BackendType>Built-In</BackendType>
  </Effect>
  <Effect>
   <Id>org.mixxx.effects.Echo</Id>
   <BackendType>Built-In</BackendType>
  </Effect>
  <Effect>
   <Id>http://example.org/plugins/Delay</Id>
   <BackendType>LV2</BackendType>
  </Effect>
 </VisibleEffects>
 <HiddenEffects/>
</MixxxEffects>
"""


def test_reads_the_effects_in_order(tmp_path):
    (tmp_path / "effects.xml").write_text(EFFECTS_XML, encoding="utf-8")
    assert read_effect_names(tmp_path) == (
        "whitenoise",
        "echo",
        "http://example.org/plugins/delay",
    )


@pytest.mark.parametrize(
    "text, reason",
    [
        (None, "Could not read"),
        ("<MixxxEffects>", "Could not read"),
        ("<MixxxEffects><HiddenEffects/></MixxxEffects>", "has no effect list"),
    ],
)
def test_warns_if_the_list_cannot_be_read(tmp_path, text, reason):
    if text is not None:
        (tmp_path / "effects.xml").write_text(text, encoding="utf-8")
    with pytest.warns(UserWarning, match=reason):
        assert read_effect_names(tmp_path) == ()


@pytest.mark.parametrize(
    "name, key",
    [("echo", "echo"), ("Pitch Shift", "pitchshift"), ("white-noise", "whitenoise")],
)
def test_effect_key(name, key):
    assert effect_key(name) == key
