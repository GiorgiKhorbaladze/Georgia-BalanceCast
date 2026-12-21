"""User interface strings, Georgian and English."""
from __future__ import annotations

LINKEDIN = "https://www.linkedin.com/in/dr-giorgi-khorbaladze-academician-b1b744103"

MONTHS = {
    "ka": ["იანვ", "თებ", "მარ", "აპრ", "მაი", "ივნ", "ივლ", "აგვ", "სექ", "ოქტ", "ნოე", "დეკ"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}
MONTHS_FULL = {
    "ka": ["იანვარი", "თებერვალი", "მარტი", "აპრილი", "მაისი", "ივნისი", "ივლისი", "აგვისტო", "სექტემბერი",
           "ოქტომბერი", "ნოემბერი", "დეკემბერი"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
}

IND = {
    "gen.total": ("ელექტროენერგიის გამომუშავება", "Electricity generation"),
    "gen.thermal.total": ("თბოსადგურები", "Thermal power plants"),
    "gen.hydro.total": ("ჰიდროსადგურები", "Hydro power plants"),
    "gen.wind.total": ("ქარის სადგურები", "Wind power plants"),
    "gen.solar.total": ("მზის სადგურები", "Solar power plants"),
    "gen.residual": ("ცალკე არ არის მიკუთვნებული", "Not separately mapped"),
    "demand.net": ("წმინდა მოხმარება", "Net consumption"),
    "demand.total_incl_losses": ("მოხმარება დანაკარგების ჩათვლით", "Consumption incl. losses"),
    "loss.plant_and_self": ("დანაკარგები და საკუთარი მოხმარება", "Losses and self-consumption"),
    "loss.transmission": ("გადაცემის დანაკარგები", "Transmission losses"),
    "exch.net.total": ("წმინდა გაცვლა", "Net exchange"),
}
COUNTRY = {"ru": ("რუსეთი", "Russia"), "az": ("აზერბაიჯანი", "Azerbaijan"), "am": ("სომხეთი", "Armenia"),
           "tr": ("თურქეთი", "Türkiye")}

T = {
    "app_title": ("Georgia BalanceCast", "Georgia BalanceCast"),
    "tagline": ("საქართველოს ელექტროენერგეტიკული ბალანსის ანალიტიკა", "Electricity balance analytics for Georgia"),
    "nav": ("განყოფილება", "Section"),
    "p_overview": ("მიმოხილვა", "Overview"),
    "p_generation": ("გამომუშავება", "Generation"),
    "p_consumption": ("მოხმარება", "Consumption"),
    "p_exchange": ("ელექტროენერგიის იმპორტ/ექსპორტი", "Electricity imports/exports"),
    "p_trends": ("გრძელვადიანი ტენდენციები", "Long-term trends"),
    "p_data": ("მონაცემები და მეთოდოლოგია", "Data and methodology"),
    "year": ("წელი", "Year"),
    "month": ("თვე", "Month"),
    "lang": ("ენა", "Language"),
    "latest": ("ბოლო გამოქვეყნებული თვე: {m} {y}", "Latest published month: {m} {y}"),
    "snapshot": ("მონაცემთა მდგომარეობა: სსე-ს ფაქტობრივი ბალანსები {f}-{y}, მოპოვებულია {r}. ავტომატური განახლება ჯერ არ არის.",
                 "Data snapshot: GSE actual balances {f}-{y}, retrieved {r}. Automatic updates are not yet enabled."),
    "gwh": ("გვტ·სთ", "GWh"),
    "ytd": ("{m1}-{m2} {y} (წლის დასაწყისიდან)", "{m1}-{m2} {y} (year to date)"),
    "full_year": ("{y} წელი", "Year {y}"),
    "vs_same": ("წინა წლის იმავე პერიოდთან: {d}", "vs same period of previous year: {d}"),
    "vs_prev": ("წინა წელთან: {d}", "vs previous year: {d}"),
    "no_compare": ("შედარება შეუძლებელია (შესადარი პერიოდი არ არის გამოქვეყნებული)",
                   "No comparison (comparable period not published)"),
    "not_published": ("არ არის გამოქვეყნებული", "Not published"),
    "net_import": ("წმინდა იმპორტი", "net import"),
    "net_export": ("წმინდა ექსპორტი", "net export"),
    "kpi_month": ("{m} {y}", "{m} {y}"),
    "monthly_title": ("თვიური გამომუშავება და მოხმარება, {y}", "Monthly generation and consumption, {y}"),
    "prev_year_bar": ("გამომუშავება {y}", "Generation {y}"),
    "all_months": ("ყველა თვე (წელი / წლის დასაწყისიდან)", "All months (year / year to date)"),
    "vs_same_month": ("წინა წლის იმავე თვესთან: {d}", "vs same month of previous year: {d}"),
    "month_not_published": ("{m} {y} არ არის გამოქვეყნებული (ცარიელი, არა ნული)", "{m} {y} is not published (blank, not zero)"),
    "mix_title": ("გამომუშავების სტრუქტურა", "Generation mix"),
    "mix_note": ("„ცალკე არ არის მიკუთვნებული“ = გამოქვეყნებული ჯამი გამოკლებული ნაჩვენები კომპონენტები (მაგ. 2016-2025 წლების ქარის სტრიქონი, რომლის მნიშვნელობაც რეესტრში დაუზუსტებელია). {ytd}",
                 "“Not separately mapped” = published total minus the components shown (e.g. the 2016-2025 wind row, whose meaning is unresolved in the label registry). {ytd}"),
    "ytd_marker": ("{y}: {m1}-{m2}, წლის დასაწყისიდან (არასრული წელი).", "{y}: {m1}-{m2}, year to date (partial year)."),
    "plants_title_1": ("გამომუშავების მიხედვით", "Power plants ranked by generation"),
    "plants_title_2": ("რანჟირებული სადგურები", ""),
    "hydro_split": ("ჰიდროსადგურები ტიპების მიხედვით", "Hydro power plants by type"),
    "heat_gen": ("თვიური გამომუშავება (წელი × თვე)", "Monthly generation (year × month)"),
    "heat_dem": ("თვიური წმინდა მოხმარება (წელი × თვე)", "Monthly net consumption (year × month)"),
    "dem_title": ("მოხმარება და დანაკარგები", "Consumption and losses"),
    "dem_note": ("წმინდა მოხმარება ხელმისაწვდომია 2000 წლიდან, მოხმარება დანაკარგების ჩათვლით - 2008 წლიდან, გადაცემის დანაკარგები - 2012 წლიდან. 1995-1999 წლების „Net Consumption“ სტრიქონი რეესტრში დაუზუსტებელია და არ გამოიყენება.",
                 "Net consumption is available from 2000, consumption incl. losses from 2008 and transmission losses from 2012. The 1995-1999 “Net Consumption” row is unresolved in the label registry and is not used."),
    "exch_title": ("იმპორტი და ექსპორტი ქვეყნების მიხედვით", "Imports and exports by country"),
    "exch_note": ("იმპორტი ნაჩვენებია ნულის ზემოთ, ექსპორტი - ნულის ქვემოთ (დაშტრიხული). წმინდა გაცვლა = იმპორტი - ექსპორტი (დადებითი = წმინდა იმპორტი), სსე-ს გამოქვეყნებული ჯამის მიხედვით. ტრანზიტი არ შედის.",
                  "Imports are shown above zero, exports below zero (hatched). Net exchange = imports minus exports (positive = net import), as published by GSE. Transit is not included."),
    "import": ("იმპორტი", "Import"),
    "export": ("ექსპორტი", "Export"),
    "net_line": ("წმინდა გაცვლა (გამოქვეყნებული)", "Net exchange (published)"),
    "exch_month": ("თვიური წმინდა გაცვლა, {y}", "Monthly net exchange, {y}"),
    "trend_title": ("წლიური ტენდენციები, სრული წლები", "Annual trends, complete years"),
    "trend_note": ("ნაჩვენებია მხოლოდ სრული წლები. {y} წლის მონაცემები ({m1}-{m2}) არასრულია და წლიურ ტენდენციაში არ შედის.",
                   "Only complete years are shown. {y} ({m1}-{m2}) is a partial year and is excluded from annual trends."),
    "download": ("ჩამოტვირთვა (CSV)", "Download (CSV)"),
    "download_note": ("ფილტრირებული ჩანაწერები წყაროს მითითებით (URL, SHA-256, ჩანაწერის ID).",
                      "Filtered records with source attribution (URL, SHA-256, record id)."),
    "author_t": ("ავტორი", "Author"),
    "author_n": ("გიორგი ხორბალაძე", "Giorgi Khorbaladze"),
    "linkedin": ("LinkedIn პროფილი", "LinkedIn profile"),
    "independent": ("დამოუკიდებელი საინფორმაციო პროექტი. არ არის სს „საქართველოს სახელმწიფო ელექტროსისტემის“ (სსე) ოფიციალური სერვისი.",
                    "Independent informational project. Not an official service of JSC Georgian State Electrosystem (GSE)."),
    "source": ("წყარო: სს „საქართველოს სახელმწიფო ელექტროსისტემა“ (სსე), საქართველოს ელექტროენერგიის ფაქტობრივი ბალანსები, gse.com.ge. ორიგინალი PDF ფაილები არ ვრცელდება.",
               "Source: JSC Georgian State Electrosystem (GSE), actual electricity balances of Georgia, gse.com.ge. Original PDFs are not redistributed."),
    "coming": ("მომდევნო ეტაპზე, დამოუკიდებელი QA-ის შემდეგ: საპროგნოზო ბალანსები და მათი შედარება ფაქტთან, ESCO-ს მონაცემები, ავტომატური განახლება.",
               "Next, after independent QA: forecast balances and their comparison with actuals, ESCO data, automatic updates."),
    "no_data": ("ამ არჩევანისთვის მონაცემები არ არის გამოქვეყნებული.", "No data published for this selection."),
    "months_pub": ("გამოქვეყნებული თვეები", "Months published"),
    "indicators": ("ინდიკატორები", "Indicators"),
    "value_gwh": ("მნიშვნელობა, გვტ·სთ", "Value, GWh"),
}


def t(key: str, lang: str, **kw) -> str:
    s = T[key][0 if lang == "ka" else 1]
    return s.format(**kw) if kw else s


def ind(key: str, lang: str) -> str:
    return IND[key][0 if lang == "ka" else 1]


def country(key: str, lang: str) -> str:
    return COUNTRY[key][0 if lang == "ka" else 1]
