import pytest

from labelkita.model import ReadError
from labelkita.phis_reader import read_phis_pdf
from conftest import FIX


def test_reads_three_labels():
    labels = read_phis_pdf(FIX / "sample-3-meds.pdf")
    assert [l.drug for l in labels] == ["METFORMIN HCL 500MG TABLET", "SIMVASTATIN 20MG TABLET",
                                        "OMEPRAZOLE 20MG KAPSUL"]
    assert [l.page for l in labels] == [1, 2, 3]


def test_reads_all_fields_of_first_label():
    l = read_phis_pdf(FIX / "sample-3-meds.pdf")[0]
    assert (l.patient_name, l.ic_number, l.rn) == ("ALI BIN CONTOH", "000101-00-0001", "RN0000001")
    assert l.instruction_lines == ["Ambil 1 biji 2 kali sehari", "selepas makan"]
    assert (l.indication, l.quantity, l.date) == ("kencing manis", "60 biji", "02/12/2026")
    assert l.facility_name == "FARMASI KLINIK KESIHATAN CONTOH"
    assert l.facility_address == "Jalan Ujian 1, 00000 Bandar Sampel. Tel: 00-0000 0000"
    assert l.prepared_by == "FARMASI CONTOH" and l.warning == "JAUHKAN DARIPADA KANAK-KANAK"


def test_second_label_instruction():
    l = read_phis_pdf(FIX / "sample-3-meds.pdf")[1]
    assert l.instruction_lines == ["Ambil 1 biji 1 kali sehari", "pada waktu malam"]
    assert l.indication == "kolesterol"


@pytest.mark.parametrize("field", ["Kuantiti:", "Nama:", "RN:", "Untuk"])
def test_missing_field_names_page_and_field(make_pdf, field):
    pdf = make_pdf(drop=field)
    with pytest.raises(ReadError, match=rf"page 1.*{field.rstrip(':')}"):
        read_phis_pdf(pdf)


def test_missing_instruction_is_reported(make_pdf):
    with pytest.raises(ReadError, match=r"page 1.*instruction"):
        read_phis_pdf(make_pdf(instruction=[]))


def test_page_without_text_is_reported(make_pdf):
    with pytest.raises(ReadError, match="page 1.*no readable text"):
        read_phis_pdf(make_pdf(blank=True))


def test_wrapped_drug_name_is_joined(make_pdf):
    pdf = make_pdf(drug_lines=["AMOXICILLIN/CLAVULANATE", "625MG TABLET"])
    assert read_phis_pdf(pdf)[0].drug == "AMOXICILLIN/CLAVULANATE 625MG TABLET"


def test_generated_fixture_matches_sample_reading(make_pdf):
    l = read_phis_pdf(make_pdf())[0]
    assert l.drug == "METFORMIN HCL 500MG TABLET" and l.quantity == "60 biji"


def test_not_a_pdf_is_reported(tmp_path):
    p = tmp_path / "x.pdf"; p.write_text("hello")
    with pytest.raises(ReadError, match="not a readable PDF"):
        read_phis_pdf(p)


def test_extra_line_after_indication_is_kept_not_dropped(make_pdf):   # review #1
    # can't tell a wrapped indication from an extra line, so it is kept (and must then be translated)
    l = read_phis_pdf(make_pdf(after_untuk=["SIMPAN DI DALAM PETI SEJUK"]))[0]
    assert "SIMPAN DI DALAM PETI SEJUK" in l.indication


def test_wrapped_indication_is_joined(make_pdf):                     # review #1
    l = read_phis_pdf(make_pdf(indication=["Untuk darah tinggi dan", "kencing manis"]))[0]
    assert l.indication == "darah tinggi dan kencing manis"


def test_footer_after_warning_is_refused(make_pdf):                  # review #2
    with pytest.raises(ReadError, match=r"page 1.*Dicetak"):
        read_phis_pdf(make_pdf(footer="Dicetak 02/12/2026 10:31 ALI BIN ABU"))


def test_two_line_address_is_kept(make_pdf):
    l = read_phis_pdf(make_pdf(address=["Jalan Ujian 1, 00000 Bandar Sampel.", "Tel: 00-0000 0000"]))[0]
    assert l.facility_address == "Jalan Ujian 1, 00000 Bandar Sampel. Tel: 00-0000 0000"

