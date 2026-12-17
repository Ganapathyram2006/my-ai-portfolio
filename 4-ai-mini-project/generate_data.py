import os
import pandas as pd

# category: (fictional entities, [(headline, snippet), ...])
DATA = {
    "Politics": (["Norvale", "Eastmere", "Qarth Bay", "Lumen Hills", "Tavira"], [
        ("{e} council approves budget of {n} million", "Members of the {e} council voted on the spending plan."),
        ("{e} mayor announces {n} new public buses", "The mayor of {e} said the buses will arrive next year."),
        ("{e} assembly debates water bill with {n} amendments", "Lawmakers in {e} discussed the proposed changes."),
        ("{e} election office registers {n} new voters", "The {e} office published the latest roll.")]),
    "Business": (["Brimco", "Zentra Foods", "Oakline", "Pavo Motors", "Kitebank"], [
        ("{e} reports quarterly revenue of {n} crore", "{e} released its quarterly results."),
        ("{e} to hire {n} workers", "The company {e} said hiring starts in January."),
        ("{e} opens {n} new outlets", "{e} confirmed the expansion in a statement."),
        ("{e} shares rise {n} points", "Traders bought {e} stock during the session.")]),
    "Tech": (["Nimbus Labs", "Quillsoft", "Arcbyte", "Vireon", "Helixa"], [
        ("{e} releases version {n} of its app", "The {e} software update adds offline mode."),
        ("{e} fixes {n} security flaws", "{e} asked users to install the patch."),
        ("{e} unveils phone with {n} hour battery", "The device from {e} goes on sale next month."),
        ("{e} data centre to add {n} servers", "{e} said the servers will support cloud customers.")]),
    "Sports": (["Harbor Hawks", "Delta Lions", "Riverton FC", "Summit Kings", "Coral Strikers"], [
        ("{e} win league match by {n} points", "{e} secured the result at home."),
        ("{e} sign player on {n} year contract", "The {e} club confirmed the signing."),
        ("{e} captain to miss {n} games with injury", "{e} medical staff gave the update."),
        ("{e} stadium to add {n} seats", "Work at the {e} ground starts soon.")]),
    "Science": (["Orion Institute", "Marlow University", "Cedar Lab", "Polar Station Nine", "Vega Centre"], [
        ("{e} study tracks {n} bird species", "Researchers at {e} published the survey."),
        ("{e} telescope records {n} new asteroids", "Astronomers at {e} reported the observations."),
        ("{e} trial tests {n} drought-resistant seeds", "Scientists at {e} are monitoring growth."),
        ("{e} team maps {n} km of seabed", "The {e} expedition used sonar.")]),
    "Entertainment": (["Mira Solen", "The Paper Kites Troupe", "Arun Vell", "Studio Lantern", "Nova Quartet"], [
        ("{e} announces tour of {n} cities", "Tickets for the {e} tour open next week."),
        ("{e} film earns {n} crore in first week", "The release from {e} is showing nationwide."),
        ("{e} to release album with {n} songs", "{e} shared the track count on Monday."),
        ("{e} wins {n} awards at Lotus ceremony", "{e} attended the event.")]),
    "Other": (["Palm District", "Greenford", "Hillcrest", "Sandport", "Maple Ward"], [
        ("{e} library adds {n} books", "The {e} library updated its collection."),
        ("{e} volunteers plant {n} saplings", "Residents of {e} joined the drive."),
        ("{e} weather office expects {n} mm of rain", "The forecast covers {e} for two days."),
        ("{e} road work to last {n} days", "Drivers in {e} should use other routes.")]),
}
SOURCES = ["Daily Meridian", "The Lantern Post", "Civic Wire", "Harbor Times"]

rows = []  # (source, headline, snippet, category, clickbait, satire)
for t in range(4):
    for e in range(5):
        for cat, (entities, templates) in DATA.items():
            head, snip = templates[t]
            i = len(rows)
            rows.append((SOURCES[i % 4], head.format(e=entities[e], n=12 + i),
                         snip.format(e=entities[e]), cat, False, False))

for head, cat in [
    ("You won't believe what Brimco did next", "Business"),
    ("This one trick from Arcbyte will change your phone forever", "Tech"),
    ("What the Delta Lions coach said will leave you speechless", "Sports"),
    ("Mira Solen's secret finally revealed, and fans can't cope", "Entertainment"),
    ("Scientists don't want you to see this Cedar Lab photo", "Science"),
    ("Norvale residents stunned by what happens at midnight", "Other"),
    ("The real reason the Tavira mayor left will shock you", "Politics"),
    ("Ten Oakline items you are buying all wrong", "Business")]:
    rows.append(("Buzz Orbit", head, "Read on to find out more.", cat, True, False))

rows.append(("The Giggle Gazette", "Norvale council votes to move Monday to the weekend",
             "A satirical column says the calendar agreed to the change.", "Politics", False, True))
rows.append(("The Giggle Gazette", "Cat appointed Kitebank chief napping officer",
             "Satire: the cat promised record naps this quarter.", "Business", False, True))

# Same event, two different versions (newest rows, so both reach the brief)
rows.append(("Daily Meridian", "Fire at Pavo Motors plant injures 4 workers",
             "Daily Meridian reported 4 injured, citing plant managers.", "Business", False, False))
rows.append(("Civic Wire", "Pavo Motors factory blaze leaves 7 hurt",
             "Civic Wire reported 7 injured, citing local hospital staff.", "Business", False, False))

start = pd.Timestamp("2026-12-15 00:00")
times = [start + pd.Timedelta(minutes=8 * i) for i in range(len(rows))]
times[-2:] = [start + pd.Timedelta("23:50:00"), start + pd.Timedelta("23:55:00")]

# Exact duplicates (only case and spacing differ)
for k in range(10):
    s, h, sn, c, cb, sat = rows[k * 7]
    rows.append((s, "  " + h.upper().replace(" ", "  ", 1), sn, c, cb, sat))
    times.append(start + pd.Timedelta(minutes=1300 + k))

ids = [f"H{i + 1:04d}" for i in range(len(rows))]
df = pd.DataFrame(rows, columns=["source", "headline", "snippet", "category",
                                 "is_clickbait", "is_satire"])
df.insert(0, "headline_id", ids)
df.insert(1, "published_at", [t.strftime("%Y-%m-%d %H:%M") for t in times])

os.makedirs("data", exist_ok=True)
df[["headline_id", "published_at", "source", "headline", "snippet"]].to_csv(
    "data/headlines.csv", index=False)
df[["headline_id", "category", "is_clickbait", "is_satire"]].to_csv(
    "data/labels.csv", index=False)

unique = df.headline.str.lower().str.split().str.join(" ").nunique()
print(f"Rows: {len(df)}, unique headlines: {unique}")  # expect 162 and 152
