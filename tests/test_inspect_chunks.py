from ingest import inspect_chunks


def test_inspect_prints_every_chunk_with_id_section_and_length(capsys):
    assert inspect_chunks.main(["--strategy", "headers"]) == 0
    out = capsys.readouterr().out
    assert out.count("=== ") == 18 and "hr_policies.md_0" in out and "Licencias y Vacaciones" in out
    assert "chars" in out
