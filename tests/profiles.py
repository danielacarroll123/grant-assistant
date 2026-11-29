"""Made-up test profiles (no real organisations) used by the batch-5 tests and the search investigation.

T10: employment / training foundation in Barcelona, EUR 150k for staff and training.
T02: association that wants EUR 800k for an educational centre (acquisition, renovation, equipment).
T05: a very different one (environment, rural Andalusia) to check that two profiles give different results.
"""
T10 = {
    "name": "Fundació Feina Oberta (test)", "mission": "We help long-term unemployed adults and young people without qualifications "
    "in Barcelona find stable jobs through vocational training, job coaching and company internships.",
    "region": "CATALUÑA", "provinces": ["Barcelona"], "municipality": "Barcelona", "legal_form": "foundation", "year_founded": 2012,
    "staff": 8, "volunteers": 10, "annual_budget": 400000,
    "beneficiaries": "Unemployed adults over 30 and young people without qualifications at risk of social exclusion.",
    "focus_areas": ["empleo", "formación", "inserción laboral"],
    "project_idea": "A 2-year employment and training programme: three trainers and two job coaches, 120 participants a year.",
    "funding_needs": {"uses": ["staff", "training"], "amount": 150000, "need_by": None, "project_budget": 200000,
                      "cofunding_amount": 50000, "partners": "maybe", "note": "Salaries of trainers and job coaches, training courses"},
    "funding": [],
}
T02 = {
    "name": "Associació Escola Nova (test)", "mission": "We run a small educational centre for children from low-income families in Hospitalet "
    "de Llobregat: after-school support, tutoring and reading classes.",
    "region": "CATALUÑA", "provinces": ["Barcelona"], "municipality": "L'Hospitalet de Llobregat", "legal_form": "association", "year_founded": 2018,
    "staff": 4, "volunteers": 30, "annual_budget": 120000,
    "beneficiaries": "Children and teenagers (6-16) from low-income families.",
    "focus_areas": ["educación", "infancia", "refuerzo escolar"],
    "project_idea": "Buy and renovate a building to move the centre to its own premises and equip it with classrooms and a library.",
    "funding_needs": {"uses": ["equipment"], "amount": 800000, "need_by": None, "project_budget": 900000,
                      "cofunding_amount": 100000, "partners": "no", "note": "Acquisition of the building, renovation and equipment"},
    "funding": [],
}
T05 = {
    "name": "Asociación Tierra Viva (test)", "mission": "We restore degraded farmland and protect birds and pollinators in rural Andalusia, "
    "working with farmers and schools on environmental education.",
    "region": "ANDALUCÍA", "provinces": ["Sevilla"], "municipality": "", "legal_form": "association", "year_founded": 2015,
    "staff": 3, "volunteers": 40, "annual_budget": 90000,
    "beneficiaries": "Farmers, rural schools and local residents.",
    "focus_areas": ["medio ambiente", "biodiversidad", "educación ambiental"],
    "project_idea": "Restore 50 hectares of field margins and run a school programme on pollinators.",
    "funding_needs": {"uses": ["programme"], "amount": 60000, "need_by": None, "project_budget": None,
                      "cofunding_amount": None, "partners": "yes", "note": ""},
    "funding": [],
}
