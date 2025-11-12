import pandas as pd

# List of European countries
european_countries = {
    'Albania', 'Andorra', 'Armenia', 'Austria', 'Azerbaijan', 'Belarus', 'Belgium', 'Bosnia and Herzegovina',
    'Bulgaria', 'Croatia', 'Cyprus', 'Czech Republic', 'Denmark', 'Estonia', 'Finland', 'France', 'Georgia',
    'Germany', 'Greece', 'Hungary', 'Iceland', 'Ireland', 'Italy', 'Kazakhstan', 'Kosovo', 'Latvia', 'Liechtenstein',
    'Lithuania', 'Luxembourg', 'Malta', 'Moldova', 'Monaco', 'Montenegro', 'Netherlands', 'North Macedonia',
    'Norway', 'Poland', 'Portugal', 'Romania', 'Russia-X', 'San Marino', 'Serbia', 'Slovakia', 'Slovenia',
    'Spain', 'Sweden', 'Switzerland', 'Turkey', 'Ukraine', 'United Kingdom', 'Vatican City'
}

# Load datasets
servers = pd.read_csv("servers.csv")
pings = pd.read_csv("pings.csv")

# Step 1: Filter only European servers by country name
europe_servers = servers[servers['country'].isin(european_countries)].sample(n=30, random_state=47)

# Step 2: Lowercase all city names
europe_servers['name'] = europe_servers['name'].str.lower()

# Step 3: Build ID <-> lowercase name mapping
id_to_name = europe_servers.set_index('id')['name'].to_dict()
selected_ids = list(id_to_name.keys())

# Step 4: Filter pings between selected servers
filtered_pings = pings[pings['source'].isin(selected_ids) & pings['destination'].isin(selected_ids)]

# Step 5: Build latency matrix
latency_matrix = pd.DataFrame(index=selected_ids, columns=selected_ids, dtype=float)

for _, row in filtered_pings.iterrows():
    src, dst = row['source'], row['destination']
    latency_matrix.at[src, dst] = row['avg']

# Step 6: Rename rows/columns using lowercase city names
latency_matrix.index = [id_to_name[i] for i in latency_matrix.index]
latency_matrix.columns = [id_to_name[i] for i in latency_matrix.columns]

# Step 7: Save and print
latency_matrix.to_csv("latency_matrix_europe_v1.csv")
print(latency_matrix.round(1))
