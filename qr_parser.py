from urllib.parse import urlparse, parse_qs


def build_reference_from_extract(extract: str) -> str:
    """
    Convert Extract first digit to Reference year code.

    Example:
    Extract = 51006
    first digit = 5
    Reference = 25

    Extract = 61006
    first digit = 6
    Reference = 26
    """

    if not extract:
        raise ValueError("Extract is empty")

    first_char = extract[0]

    if not first_char.isdigit():
        raise ValueError(
            f"Extract first character must be digit, but got: {first_char}"
        )

    reference = "2" + first_char

    return reference


def parse_qr(qr_text: str) -> dict:
    """
    Parse QRCode text and return Model, Extract, Reference, QRCode.

    QR example:
    https://club.Panasonic.jp/r/?v=1&h=EH-NE8N-W&s=51006

    Result:
    Model = EH-NE8N-W
    Extract = 51006
    Reference = 25
    """

    if not qr_text:
        raise ValueError("QRCode is empty")

    parsed = urlparse(qr_text)
    params = parse_qs(parsed.query)

    model = params.get("h", [""])[0]
    extract = params.get("s", [""])[0]

    if not model:
        raise ValueError("Missing parameter h (Model)")

    if not extract:
        raise ValueError("Missing parameter s (Extract)")

    reference = build_reference_from_extract(extract)

    return {
        "model": model,
        "extract": extract,
        "reference": reference,
        "qr_code": qr_text
    }