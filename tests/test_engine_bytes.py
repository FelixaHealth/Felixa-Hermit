"""The vendored engine (server/ptb_app/engine) is a byte for byte copy of the Felixa PTB engine (VENDORED.md: "Do not edit it here; change it in the source and copy it again"). tests/test_engine_equivalence.py compares
what the engine says; this compares the bytes of every file in the folder, so a comment added to a file, a changed data value, a file that went missing or a file that was added cannot go unseen.
A change that is meant (a new copy of the engine) is made by writing the new hashes below: `python3 -c` over `sha256(path.read_bytes())` of every file in the folder, relative paths with `/`.
It does not say that the copy is the right one: the hashes are in this file, so a meant copy is accepted once they are rewritten with it. VENDORED.md is in the list too (a change to it needs its hash) and names the source
commit; tests/test_engine_equivalence.py compares the answers with the source folder when that is on this computer."""
import hashlib
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent / "server" / "ptb_app" / "engine"
IGNORED = ("__pycache__", ".DS_Store")

SHA256 = {
    "VENDORED.md": "2a59074e4d99226fae5ff3e691c2dd6d42833944ca8a86ca27b927b0adab866f",
    "__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "be_acts.py": "3940830d50f1f129f154281ef9185fe20669cd332d6e7c04a99cafc079bd7654",
    "be_stance.py": "51b8f1c100471d1af7c96d32eda6bf32a2b91b13dd34866c2db96ca20cd9fd7a",
    "data/ptb_behaviours.json": "25a3a3b2dde2f376a7868ed80da99c007e10ebb148f5ae735486fd9f9a74083c",
    "data/ptb_confidence_params.json": "36da6639e3d5ccfb0b7fab9557216236acad90938b8d864a11a25e2f04511b93",
    "data/ptb_cue_ids.json": "34dabc9ef29e4aa44bf0fc637c4d4e9077701fbc31cafae551d3d8ddd6d8a8a2",
    "data/ptb_cues/act_words.json": "aeb05a76f09401897596ab3d4f2d618e429e97db9f5cbb282009bf8bc2c6f865",
    "data/ptb_cues/alc.json": "81db2597fd20a79709a10af8a1a7268fe312469d9582f0f54f8e6494357e790b",
    "data/ptb_cues/aut.json": "cd35940db2d1f38a35fe277a36816b847c3ab4c34a8019fbc33b888d5d191816",
    "data/ptb_cues/bla.json": "9d5251d3eb8861fdad3943fd0b3c9f0a78ecaaab2d08dd284ab40da2a758dc81",
    "data/ptb_cues/cnt.json": "ed28b2b10ee82bed102fac3fb7e6cab67f541f758673268c9463df2f3f94f89e",
    "data/ptb_cues/ctl.json": "07c8eafd1169f2b90f653ca7d60400330d6153b8b34d57ca2ab88e55249f69b1",
    "data/ptb_cues/ctm.json": "218824499f913397ca4c5893594c8cc0409c38ee46b3a5cdb024836d19767c67",
    "data/ptb_cues/dis.json": "0f2f58b094affaa83d799baea677694631140b297449a98b3ff0c3884d891593",
    "data/ptb_cues/exc.json": "547a234b9c18977292c7eb02a597208e8b225514c9fa83bbe8aecf66dbf378df",
    "data/ptb_cues/gui.json": "71af252b21a3801b0fe87be282b3ea153c0bc28ca754bef249be44bc166cec42",
    "data/ptb_cues/pas.json": "461f0c937007101c1d5075b78a8549c24a38afeab6ac1b388ea7601b27cc3c12",
    "data/ptb_cues/pp.json": "1db0ed3a42a4dd838fd75126a9a253422350654724e3a7204faa5234003f299a",
    "data/ptb_cues/pro.json": "aa6feea0268db5b8bca138475b0e04f019b096fca1ffcb754ef87a058434e7c8",
    "data/ptb_cues/rea.json": "7f6b358474c2289765ac7fdca1fbcc9bede1300828fde11d76aefc14143aa580",
    "data/ptb_cues/rep.json": "9b2bb289fa37e35591bf781b973229929c322e3a2a947aba8441fa7feb35666c",
    "data/ptb_cues/wdr.json": "821b1c91fb901222772fba4ce9d80ba495db8708403f49ba0221cf4c5bbac60c",
    "data/ptb_manifest.json": "c7a944e60d99c23df803a9c7489a9196de77c3c636a8dc99624100fb7aa1936d",
    "data/ptb_risk_params.json": "4aa37144c87f7ae02081d64903c86825073bd50375967d1cfc1ec8dc140a5c62",
    "data/ptb_severity.json": "e7790eb23c706eea2e256fd23df6c1871b9ebacd3dd4b94ede0f618b9745dbee",
    "data/ptb_spec_schema.json": "42f1d4276789893310f8eb0196689f939453a0ae09f9eb0ec923459b7c2c565c",
    "data/ptb_specs/spec_a_d.json": "a2df2e66744d4619721fbef6fadb2dbdbbd89a3baa94c32723221d366fd73778",
    "data/ptb_specs/spec_e_h.json": "d03c47fb82917986705c74edd537107bdd8628887176dfa5194b7f691dec3c34",
    "data/ptb_specs/spec_i_l.json": "17f508dd11b35e3366c8c308423f449bf5df160c402e738f03cbe79ba2e10b7f",
    "data/ptb_specs/spec_m_n.json": "ce56e47f6f962f0c38b4f41f40e20a7ee5a6e7f44539ef4c9b83fa3e2f16de98",
    "org_signals.py": "e286d03419111a4cf7f212af2223039bf3f3284b2172d75c4c0f75744dcd88f7",
    "ptb_boundary.py": "0397c54c808c5ba6eff3517b2aca50777983648b82e89c3b7ce6bdd8dabfc7c3",
    "ptb_catalogue.py": "99de59b9bc00e5911f2eb1e50c02277db55152765cfb41682c9db6bbc060c0ee",
    "ptb_confidence.py": "f7b2fc12da123ba16a0003f3630dc359f0ac8deda3703d9ebccb8b97154a6c09",
    "ptb_config.py": "6e0946ead5460c36956f77644f3d1acca93b306648dc866152e72e150e3d956d",
    "ptb_cues.py": "b22dd55e8fc604691012fe39e755c026259fff35dfde6a0cd156189a57e53bb5",
    "ptb_engine.py": "0b8c09cdf1a636c5bded243c1f20e698cac2759320d479f8bc68ddf5d7c88fad",
    "ptb_llm.py": "5734d368905a0b27367190bdfe5925f5c81e3714638bfe5b0fbfefcda5b9ca95",
    "ptb_prompt.py": "5b0f9bb23868a3a85d2849f4255be5b68c87666f94f700a29d3acbace6e70323",
    "ptb_reader.py": "e110f93c0f414619168573478e596e309d41e5814c92a4217cdd46ddb59cd681",
    "ptb_risk.py": "eb4a6d7e04ac4a4ccaed805bf8c9d6ccb011ae9250dc5e14ee0a34daba5cc1e4",
    "ptb_specs.py": "be3448da79d5ba9cd95ebdb6107203a58fe0c2c29f8ce2a6c3d86f8876178e1f",
    "ptb_types.py": "686d2c158a2a1bce1fffe7a5ac37d2c8df0a17f60b0b63f0cbd7080bf6946f4a",
}


def on_disk() -> dict[str, str]:
    return {p.relative_to(ENGINE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ENGINE.rglob("*")) if p.is_file() and not any(part in IGNORED for part in p.parts)}


def test_every_file_of_the_vendored_engine_is_byte_identical_to_the_copy_that_was_checked():
    got = on_disk()
    changed = sorted(name for name in SHA256 if name in got and got[name] != SHA256[name])
    missing = sorted(set(SHA256) - set(got)); added = sorted(set(got) - set(SHA256))
    assert not (changed or missing or added), f"the vendored engine is not byte identical: changed {changed}, missing {missing}, added {added}"
