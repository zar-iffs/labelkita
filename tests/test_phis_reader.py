import pytest

from labelkita.model import ReadError
from labelkita.phis_reader import read_phis_pdf
from conftest import FIX


def test_reads_three_labels():
    labels = read_phis_pdf(FIX / "sample-3-meds.pdf")
    assert [l.drug for l in labels] == ["Metformin 500mg Tab", "Simvastatin 20mg Tab", "Omeprazole 20mg Cap"]
    assert [l.page for l in labels] == [1, 2, 3]


def test_reads_all_fields_of_first_label():
    l = read_phis_pdf(FIX / "sample-3-meds.pdf")[0]
    assert l.facility == "KLINIK KESIHATAN CONTOH (Tel: 000000000)"
    assert (l.patient_name, l.ref_no, l.clinic, l.ic_number) == (
        "ALI BIN CONTOH", "KKE00000000000001", "Klinik Pesakit Luar", "00XXXXXX0001")
    assert (l.dose_line, l.route, l.how_to_use, l.notes) == (
        "Ambil 1 biji 2 Kali Sehari", "", "Sila ambil ubat SELEPAS makan", "")
    assert (l.indication, l.period, l.quantity, l.price) == (
        "Kencing manis", "01/12/26-30/12/26 [30 hari]", "60 biji", "RM12.00")
    assert (l.warning, l.printed_at) == ("UBAT TERKAWAL JAUHI DARIPADA KANAK-KANAK", "02/12/2026 09:30 AM")


# --- the five labels of a real MyPhIS PDF, anonymised -------------------------------------------

REAL = FIX / "phis-real-anon-5-meds.pdf"


def test_real_label_every_field():
    insulin, pred, supp, ear, telmi = read_phis_pdf(REAL)
    assert (insulin.drug, insulin.dose_line, insulin.route) == (
        "Mixtard-30 100 IU/mL Penfill", "Suntik 1 unit 2 kali sehari", "Dibawah Kulit")
    assert insulin.how_to_use == ""
    assert insulin.notes == "Suntik 30 minit SEBELUM makan. Simpan dalam petisejuk (2-8 C). Jangan Dibekukan."
    assert (insulin.indication, insulin.quantity, insulin.price) == (
        "Kencing manis", "16 penfill cartridge", "RM128.00")
    assert insulin.period == "01/12/26-19/01/27 [50 hari]"

    assert (pred.dose_line, pred.route, pred.indication) == ("Ambil 6 biji 1 Kali Sehari", "", "")
    assert pred.how_to_use == "Sila ambil ubat SELEPAS makan"
    assert pred.notes == ("Ambil dos ubat mengikut arahan doktor/ ahli farmasi. "
                          "Jangan berhenti ambil ubat dengan tiba-tiba.")

    assert (supp.drug, supp.dose_line) == ("Benzyl B, Zinc & Balsam Peru Suppository",
                                           "Masukkan 1 supp 2 kali sehari, bila perlu")
    assert (supp.route, supp.how_to_use, supp.indication) == ("ke dalam dubur", "Dimasukkan dlm dubur", "Buasir")

    assert (ear.route, ear.how_to_use) == ("Dalam Telinga Kanan dan Kiri", "Dititis dalam telinga")
    assert ear.notes == "Lupuskan ubat 1 bulan selepas dibuka. Tarikh Luput:."
    assert (ear.quantity, ear.price) == ("25 bottle", "RM294.75")

    assert (telmi.how_to_use, telmi.notes, telmi.indication) == (
        "Boleh diambil SEBELUM ATAU SELEPAS makan", "", "Tekanan Darah Tinggi")


# --- refusing what it can't place --------------------------------------------------------------

@pytest.mark.parametrize("field, named", [
    ("patient", "patient name"), ("ref", "reference number"), ("drug", "drug name"), ("dose", "dose line"),
    ("route", "route"), ("indication", "indication"), ("period", "supply period"), ("warning", "warning"),
])
def test_missing_field_names_page_and_field(make_pdf, field, named):
    with pytest.raises(ReadError, match=rf"page 1.*{named}"):
        read_phis_pdf(make_pdf(drop=field))


def test_page_without_text_is_reported(make_pdf):
    with pytest.raises(ReadError, match="page 1.*no readable text"):
        read_phis_pdf(make_pdf(blank=True))


def test_wrapped_drug_name_is_joined(make_pdf):
    pdf = make_pdf(drug=["Amoxicillin/Clavulanate", "625mg Tab"])
    assert read_phis_pdf(pdf)[0].drug == "Amoxicillin/Clavulanate 625mg Tab"


def test_wrapped_notes_are_joined(make_pdf):
    l = read_phis_pdf(make_pdf(how="", notes=["Simpan dalam petisejuk (2-8 C).", "Jangan Dibekukan."]))[0]
    assert (l.how_to_use, l.notes) == ("", "Simpan dalam petisejuk (2-8 C). Jangan Dibekukan.")


def test_how_to_use_and_notes_kept_apart(make_pdf):
    l = read_phis_pdf(make_pdf(how="Sila ambil ubat SELEPAS makan", notes=["Jangan kunyah."]))[0]
    assert (l.how_to_use, l.notes) == ("Sila ambil ubat SELEPAS makan", "Jangan kunyah.")


def test_dash_means_no_route_or_indication(make_pdf):
    l = read_phis_pdf(make_pdf(route="-", indication=["-"]))[0]
    assert (l.route, l.indication) == ("", "")


def test_not_a_pdf_is_reported(tmp_path):
    p = tmp_path / "x.pdf"; p.write_text("hello")
    with pytest.raises(ReadError, match="not a readable PDF"):
        read_phis_pdf(p)


def test_unknown_line_after_warning_is_refused(make_pdf):
    with pytest.raises(ReadError, match=r"page 1.*unexpected line.*Dicetak oleh"):
        read_phis_pdf(make_pdf(extra={"warning": [("Helvetica", 5, "Dicetak oleh ALI BIN ABU")]}))


def test_unknown_line_in_the_middle_is_refused(make_pdf):
    with pytest.raises(ReadError, match=r"page 1.*SIMPAN"):
        read_phis_pdf(make_pdf(extra={"route": [("Helvetica-Bold", 12, "SIMPAN DI DALAM PETI SEJUK")]}))


def test_price_column_must_be_ringgit(make_pdf):
    with pytest.raises(ReadError, match=r"page 1.*unexpected line"):
        read_phis_pdf(make_pdf(price="12.00"))


def test_label_without_price_is_read(make_pdf):
    assert read_phis_pdf(make_pdf(price=""))[0].price == ""
