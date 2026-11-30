import pytest

from assist.prompts import PromptNotFoundError, load_prompt, render


def test_render_replaces_placeholders_without_format():
    assert render("a {x} {y} {z}", x="1", y="{z}") == "a 1 {z} {z}"


def test_load_prompt_reads_yaml(tmp_path):
    (tmp_path / "p.yaml").write_text(
        "id: answer\nversion: answer_v1\ndescription: d\nsystem: s\nuser_template: '{question}'\n"
        "refusal_text: No sé.\n",
        encoding="utf-8",
    )
    p = load_prompt("answer_v1", prompts_dir=tmp_path)
    assert p.system == "s" and p.refusal_text == "No sé."


def test_unknown_prompt_lists_available(tmp_path):
    (tmp_path / "p.yaml").write_text(
        "id: j\nversion: judge_v1\ndescription: d\nsystem: s\nuser_template: u\n", encoding="utf-8"
    )
    with pytest.raises(PromptNotFoundError, match="judge_v1"):
        load_prompt("nope", prompts_dir=tmp_path)


def test_judge_prompts_load_and_render():
    from assist.prompts import load_prompt, render

    for version in ("judge_v1", "judge_v2"):
        p = load_prompt(version)
        out = render(p.user_template, chunks="[a.md_0] x", answer="y [a.md_0]")
        assert "[a.md_0] x" in out and "y [a.md_0]" in out and "{" not in out.replace("{\"", "")


def test_default_judge_prompt_is_v2():
    from assist.config import load_settings

    assert load_settings(env_file=None).judge_prompt == "judge_v2"
