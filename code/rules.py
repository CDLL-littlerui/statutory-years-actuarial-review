"""Statutory compensation rules, encoded literally.

Sources:
  最高人民法院关于审理人身损害赔偿案件适用法律若干问题的解释（法释〔2022〕14号）
    第12条 残疾赔偿金：伤残等级 × 上一年度城镇居民人均可支配收入 × 20年；六十周岁以上的，年龄每增加一岁减少一年；
          七十五周岁以上的，按五年计算。
    第15条 死亡赔偿金：同样的20年、60/75岁规则。
    第16条 被扶养人生活费计入残疾赔偿金或者死亡赔偿金。
    第17条 被扶养人生活费：按城镇居民人均消费支出；未成年人计算至十八周岁；无劳动能力又无其他生活来源的，
          计算二十年，六十周岁以上的年龄每增加一岁减少一年，七十五周岁以上的按五年计算；
          被扶养人有数人的，年赔偿总额累计不超过上一年度城镇居民人均消费支出额。
  《民法典》第1259条：民法所称的“以上”包括本数，故“六十周岁以上”含60周岁。
  《工伤保险条例》第39条：一次性工亡补助金 = 上一年度全国城镇居民人均可支配收入 × 20（无年龄递减）。
  《国家赔偿法》第34条：死亡赔偿金、丧葬费总额 = 国家上年度职工年平均工资 × 20（无年龄递减）。
Disability grade coefficients (一级100% … 十级10%) are the common judicial practice, not in the interpretation's text.
"""


def statutory_years(age):
    """Compensation years under arts 12/15 (and the adult branch of art 17). age = completed years."""
    if age < 0:
        raise ValueError("age must be >= 0")
    if age >= 75:
        return 5
    if age >= 60:
        return 20 - (age - 60)
    return 20


def disability_coefficient(grade):
    if grade not in range(1, 11):
        raise ValueError("grade 1..10")
    return (11 - grade) / 10


def death_compensation(age, income):
    return income * statutory_years(age)


def disability_compensation(age, grade, income):
    return income * disability_coefficient(grade) * statutory_years(age)


def dependant_years(dep_age, minor=None):
    """Art 17: minors to age 18; adults with no ability to work and no other income: statutory_years."""
    minor = dep_age < 18 if minor is None else minor
    return max(18 - dep_age, 0) if minor else statutory_years(dep_age)


def dependant_living_expenses(dependants, consumption, loss_share=1.0):
    """dependants: list of (age, n_supporters). Returns total; per-year total capped at `consumption` (art 17 para 2).
    loss_share: degree of lost working capacity of the supporter (1.0 for death)."""
    years = {i: dependant_years(a) for i, (a, _) in enumerate(dependants)}
    total, horizon = 0.0, max(years.values()) if years else 0
    for t in range(horizon):
        annual = sum(consumption / n for i, (a, n) in enumerate(dependants) if t < years[i])
        total += min(annual, consumption) * loss_share
    return total


def work_injury_lump_sum(national_urban_income):
    return 20 * national_urban_income


def state_compensation_death(national_avg_wage):
    return 20 * national_avg_wage
