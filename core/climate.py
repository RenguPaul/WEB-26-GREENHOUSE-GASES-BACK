import math


REFERENCE_CO2_PPM = 280.0
CLIMATE_SENSITIVITY_C = 3.0


def calculate_temperature_change(
    concentration_ppm: float,
    global_warming_potential_100y: float,
) -> float:
    """
    Упрощённая учебная модель изменения температуры.

    C_eff = concentration_ppm * GWP100

    ΔT = S * log2(C_eff / C0)

    S  = 3 °C
    C0 = 280 ppm

    Важно: это учебное приближение, а не полноценная
    физическая климатическая модель.
    """

    if not math.isfinite(concentration_ppm):
        raise ValueError("Концентрация должна быть конечным числом")

    if not math.isfinite(global_warming_potential_100y):
        raise ValueError("GWP100 должен быть конечным числом")

    if concentration_ppm <= 0:
        raise ValueError("Концентрация должна быть больше нуля")

    if global_warming_potential_100y <= 0:
        raise ValueError("GWP100 должен быть больше нуля")

    effective_concentration = (
        concentration_ppm * global_warming_potential_100y
    )

    return round(
        CLIMATE_SENSITIVITY_C
        * math.log2(
            effective_concentration / REFERENCE_CO2_PPM
        ),
        1,
    )