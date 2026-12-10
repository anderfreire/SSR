"""Calibrated Likert 1-5 anchor sets in Ecuadorian / neutral Spanish."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AnchorSet:
    """Five ordered anchor statements representing Likert levels 1 through 5."""

    name: str
    phrases: tuple[str, str, str, str, str]


PURCHASE_INTENT_ANCHORS: list[AnchorSet] = [
    AnchorSet(
        name="direct_intent_ec",
        phrases=(
            "Para nada, no lo usaría ni pagaría por esto bajo ninguna circunstancia.",
            "Lo dudo mucho, no me convence y probablemente no lo usaría.",
            "Me es indiferente, tal vez lo probaría si no tuviera otra opción.",
            "Me parece bastante útil, es muy probable que sí lo use o lo contrate.",
            "De una, lo necesito y lo usaría o pagaría por esto sin pensarlo.",
        ),
    ),
    AnchorSet(
        name="value_for_money_ec",
        phrases=(
            "Es una pérdida total de plata y tiempo, no aporta ningún valor.",
            "Caro o complicado para lo que ofrece, no justifica el gasto.",
            "Está aceptable, aunque no veo claro si vale lo que cuesta.",
            "Buena relación costo-beneficio, resuelve un problema real que tengo.",
            "Excelente propuesta, vale cada centavo y supera lo que uso actualmente.",
        ),
    ),
    AnchorSet(
        name="trust_adoption_ec",
        phrases=(
            "Me genera desconfianza total, prefiero quedarme con lo tradicional.",
            "No me da mucha seguridad, tendría demasiadas dudas antes de probarlo.",
            "Tendría que ver si a otros les funciona antes de animarme.",
            "Se ve confiable y práctico, me animaría a probarlo pronto.",
            "Confío plenamente en la idea, lo adoptaría hoy mismo y lo recomendaría.",
        ),
    ),
]
