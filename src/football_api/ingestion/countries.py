"""FIFA trigrams → the country codes teams use (ISO 3166-1 alpha-2, `GB-*` for the home nations).

Squad files write a club player's nationality as a FIFA trigram (`Gianluigi DONNARUMMA (ITA)`).
States that no longer exist map to None, as their national teams have no country code.
"""

FIFA_TO_ISO: dict[str, str | None] = {
    "ALB": "AL", "ALG": "DZ", "ANG": "AO", "ARG": "AR", "ARM": "AM", "AUS": "AU", "AUT": "AT", "AZE": "AZ",
    "BEL": "BE", "BEN": "BJ", "BFA": "BF", "BIH": "BA", "BLR": "BY", "BOL": "BO", "BRA": "BR", "BUL": "BG",
    "CAN": "CA", "CGO": "CG", "CHI": "CL", "CHN": "CN", "CIV": "CI", "CMR": "CM", "COD": "CD", "COL": "CO",
    "CPV": "CV", "CRC": "CR", "CRO": "HR", "CTA": "CF", "CUB": "CU", "CUW": "CW", "CYP": "CY", "CZE": "CZ",
    "DEN": "DK", "DOM": "DO", "ECU": "EC", "EGY": "EG", "ENG": "GB-ENG", "EQG": "GQ", "ESP": "ES", "FIJ": "FJ",
    "FIN": "FI", "FRA": "FR", "FRG": "DE", "GAB": "GA", "GEO": "GE", "GER": "DE", "GHA": "GH", "GRE": "GR",
    "GUA": "GT", "GUI": "GN", "GUY": "GY", "HAI": "HT", "HON": "HN", "HUN": "HU", "IRL": "IE", "IRN": "IR",
    "IRQ": "IQ", "ISL": "IS", "ISR": "IL", "ITA": "IT", "JAM": "JM", "JPN": "JP", "KAZ": "KZ", "KEN": "KE",
    "KOR": "KR", "KSA": "SA", "LBR": "LR", "LBY": "LY", "LUX": "LU", "LVA": "LV", "MAR": "MA", "MCO": "MC",
    "MDA": "MD", "MEX": "MX", "MKD": "MK", "MLI": "ML", "MNE": "ME", "MOZ": "MZ", "MTN": "MR", "MTQ": "MQ",
    "NAM": "NA", "NED": "NL", "NGA": "NG", "NIR": "GB-NIR", "NOR": "NO", "NZL": "NZ", "PAN": "PA", "PAR": "PY",
    "PER": "PE", "PLE": "PS", "PNG": "PG", "POL": "PL", "POR": "PT", "PRK": "KP", "QAT": "QA", "ROU": "RO",
    "RSA": "ZA", "RUS": "RU", "SCO": "GB-SCT", "SEN": "SN", "SLE": "SL", "SLV": "SV", "SOL": "SB", "SRB": "RS",
    "SUI": "CH", "SVK": "SK", "SVN": "SI", "SWE": "SE", "SYR": "SY", "TAH": "PF", "TAN": "TZ", "THA": "TH",
    "TOG": "TG", "TRI": "TT", "TUN": "TN", "TUR": "TR", "UAE": "AE", "UGA": "UG", "UKR": "UA", "URU": "UY",
    "USA": "US", "UZB": "UZ", "VAN": "VU", "VEN": "VE", "WAL": "GB-WLS", "ZAM": "ZM", "ZIM": "ZW",
    # States that no longer exist
    "TCH": None, "URS": None, "YUG": None,
}  # fmt: skip


def country_of(trigram: str) -> str | None:
    """The country code for a FIFA trigram; KeyError for one this table doesn't know."""
    return FIFA_TO_ISO[trigram]
