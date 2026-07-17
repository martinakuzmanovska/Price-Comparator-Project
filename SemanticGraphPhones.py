#!/usr/bin/env python
# coding: utf-8

from rdflib import Graph, Literal, RDF, RDFS, Namespace
from rdflib.namespace import XSD
import pandas as pd
import re
import http.server
import socketserver
import threading

# Load dataset
file_path = "scrapers/matched_phones_table.csv"  # Adjust for your local environment
df = pd.read_csv(file_path)

# Define namespace
EX = Namespace("http://localhost:8990/phones#")  # Use localhost for testing

# Create RDF graph
g = Graph()
g.bind("ex", EX)

# Define classes and properties
g.add((EX.Phone, RDF.type, RDFS.Class))
g.add((EX.Store, RDF.type, RDFS.Class))
g.add((EX.Sale, RDF.type, RDFS.Class))  # Sale entity to link phone, store, and price

g.add((EX.ram, RDF.type, RDF.Property))
g.add((EX.rom, RDF.type, RDF.Property))
g.add((EX.isSoldAt, RDF.type, RDF.Property))
g.add((EX.store, RDF.type, RDF.Property))
g.add((EX.hasPrice, RDF.type, RDF.Property))
g.add((EX.hasURL, RDF.type, RDF.Property))

# Helper function to create safe URIs
def safe_uri(text):
    return re.sub(r'[^A-Za-z0-9_]', '_', text)

# Iterate through dataset and build RDF triples
# Iterate through dataset and build RDF triples
for i, row in df.iterrows():
    # Unique phone identifier: include RAM and ROM to differentiate
    phone_name = row['Name_neptun'] if pd.notna(row['Name_neptun']) else row['Name_anhoch']
    phone_color = row['Color_neptun'] if pd.notna(row['Color_neptun']) else row['Color_anhoch']
    ram = row['RAM_neptun'] if pd.notna(row['RAM_neptun']) else row['RAM_anhoch']
    rom = row['ROM_neptun'] if pd.notna(row['ROM_neptun']) else row['ROM_anhoch']

    # Include RAM and ROM in the ID to distinguish phones with same name/color
    phone_id = f"{phone_name}_{phone_color}_{ram}_{rom}"
    phone_uri = EX[safe_uri(phone_id)]
    g.add((phone_uri, RDF.type, EX.Phone))
    g.add((phone_uri, RDFS.label, Literal(f"{phone_name} {phone_color} {ram}/{rom}")))

    # RAM/ROM
    if pd.notna(ram):
        g.add((phone_uri, EX.ram, Literal(ram)))
    if pd.notna(rom):
        g.add((phone_uri, EX.rom, Literal(rom)))

    # Add store relations with Sale nodes
    if pd.notna(row['Price_neptun']):
        store_uri = EX.Neptun
        g.add((store_uri, RDF.type, EX.Store))
        sale_node = EX[f"{safe_uri(phone_id)}_{store_uri.split('#')[-1]}"]
        g.add((sale_node, RDF.type, EX.Sale))
        g.add((sale_node, EX.store, store_uri))
        g.add((sale_node, EX.hasPrice, Literal(float(row['Price_neptun']), datatype=XSD.decimal)))
        g.add((phone_uri, EX.isSoldAt, sale_node))
        if pd.notna(row.get('URL_neptun')):
            g.add((sale_node, EX.hasURL, Literal(row['URL_neptun'])))

    if pd.notna(row['Price_anhoch']):
        store_uri = EX.Anhoch
        g.add((store_uri, RDF.type, EX.Store))
        sale_node = EX[f"{safe_uri(phone_id)}_{store_uri.split('#')[-1]}"]
        g.add((sale_node, RDF.type, EX.Sale))
        g.add((sale_node, EX.store, store_uri))
        g.add((sale_node, EX.hasPrice, Literal(float(row['Price_anhoch']), datatype=XSD.decimal)))
        g.add((phone_uri, EX.isSoldAt, sale_node))
        if pd.notna(row.get('URL_anhoch')):
            g.add((sale_node, EX.hasURL, Literal(row['URL_anhoch'])))


# Save ontology to Turtle
output_file = "phones_ontology_second.ttl"
g.serialize(destination=output_file, format="turtle")
print(f"Ontology saved as {output_file}")

# Optional: simple SPARQL query to test
query = """
PREFIX ex: <http://localhost:8990/phones#>
SELECT ?phoneLabel ?neptunPrice ?anhochPrice
WHERE {
  ?phone a ex:Phone ;
         rdfs:label ?phoneLabel ;
         ex:isSoldAt ?neptunSale, ?anhochSale .
  ?neptunSale ex:store ex:Neptun ; ex:hasPrice ?neptunPrice .
  ?anhochSale ex:store ex:Anhoch ; ex:hasPrice ?anhochPrice .
  FILTER (?anhochPrice < ?neptunPrice)
}
ORDER BY ?phoneLabel
"""

print("Example SPARQL query prepared. Ontology ready for querying.")

# Serve ontology files for localhost
def serve_files():
    handler = http.server.SimpleHTTPRequestHandler
    with socketserver.TCPServer(("", 8990), handler) as httpd:
        print("Serving ontology at http://localhost:8990")
        httpd.serve_forever()

thread = threading.Thread(target=serve_files, daemon=True)
thread.start()

try:
    while True:
        pass
except KeyboardInterrupt:
    print("\nServer stopped.")
