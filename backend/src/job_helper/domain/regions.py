"""The countries of each region a search profile can choose."""

from collections.abc import Mapping

# Source: the regions of the UN M49 standard. The differences:
# - europe also has Cyprus (CY).
# - middle_east is Western Asia without Armenia, Azerbaijan, Georgia and Cyprus,
#   plus Iran and Egypt.
# - asia also has Taiwan (TW).
# north_america is Northern America, and latin_america is Latin America and the Caribbean.
# Antarctica (AQ) is in no region.
REGION_COUNTRIES: Mapping[str, frozenset[str]] = {
    "europe": frozenset(
        (
            "AD AL AT AX BA BE BG BY CH CY CZ DE DK EE ES FI FO FR GB GG GI GR HR HU "
            "IE IM IS IT JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SJ "
            "SK SM UA VA"
        ).split()
    ),
    "africa": frozenset(
        (
            "AO BF BI BJ BW CD CF CG CI CM CV DJ DZ EG EH ER ET GA GH GM GN GQ GW IO "
            "KE KM LR LS LY MA MG ML MR MU MW MZ NA NE NG RE RW SC SD SH SL SN SO SS "
            "ST SZ TD TF TG TN TZ UG YT ZA ZM ZW"
        ).split()
    ),
    "asia": frozenset(
        (
            "AE AF AM AZ BD BH BN BT CN CY GE HK ID IL IN IQ IR JO JP KG KH KP KR KW "
            "KZ LA LB LK MM MN MO MV MY NP OM PH PK PS QA SA SG SY TH TJ TL TM TR TW "
            "UZ VN YE"
        ).split()
    ),
    "middle_east": frozenset("AE BH EG IL IQ IR JO KW LB OM PS QA SA SY TR YE".split()),
    "north_america": frozenset("BM CA GL PM US".split()),
    "latin_america": frozenset(
        (
            "AG AI AR AW BB BL BO BQ BR BS BV BZ CL CO CR CU CW DM DO EC FK GD GF GP "
            "GS GT GY HN HT JM KN KY LC MF MQ MS MX NI PA PE PR PY SR SV SX TC TT UY "
            "VC VE VG VI"
        ).split()
    ),
    "oceania": frozenset(
        (
            "AS AU CC CK CX FJ FM GU HM KI MH MP NC NF NR NU NZ PF PG PN PW SB TK TO TV UM VU WF WS"
        ).split()
    ),
}
