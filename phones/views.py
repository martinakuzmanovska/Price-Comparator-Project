from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rdflib import Graph, Literal
from google.generativeai import configure, GenerativeModel
from google.generativeai.types import HarmCategory, HarmBlockThreshold
import os, json

# Load ontology once at startup
g = Graph()
try:
    g.parse("phones_ontology.ttl", format="turtle")
except FileNotFoundError:
    print("⚠️ phones_ontology.ttl not found. Place it in the same directory as views.py")

# Configure Gemini

from django.shortcuts import render

def frontend_view(request):
    return render(request, 'frontend.html')

def phone_details_view(request):
    return render(request, 'phone-details.html')

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rdflib import Graph, Literal, RDFS
import json


@csrf_exempt
def api_endpoint(request):
    """
    Handles POST requests from the frontend, uses Gemini to convert a natural
    language query into SPARQL, executes the query against a Turtle file,
    and returns JSON data.
    """
    if request.method == 'POST':
        try:
            # Decode the JSON payload from the request body
            data = json.loads(request.body)
            query_text = data.get('query', '')
            
            # Configure the Gemini API with your API key
            gemini_api_key = os.environ.get("GEMINI_API_KEY")
            if not gemini_api_key:
                return JsonResponse({"error": "GEMINI_API_KEY environment variable not set."}, status=500)
            
            configure(api_key=gemini_api_key)

            # Define the prompt for the model. The more detailed the context,
            # the better the SPARQL query generation will be.
            prompt = f"""
You are an expert at generating SPARQL queries.
Ontology namespace: http://localhost:8990/phones#

Classes: Phone, Store, Sale
Properties: ram, rom, isSoldAt, store, hasPrice, hasURL, rdfs:label

Instructions:
- Always include the phone's ram, rom, and the URLs of the stores in the results.
- Always include the price of the phone in both Neptun and Anhoch stores.
- If a phone is not sold in a store, return NaN or null for the price and URL.
- Handle phones with the same name but different RAM/ROM as separate entities.

Example:
Q: Which phones are cheaper at Anhoch than Neptun?
A:
PREFIX ex: <http://localhost:8990/phones#>
SELECT ?phoneLabel ?ram ?rom ?neptunPrice ?anhochPrice ?neptunURL ?anhochURL
WHERE {{
  ?phone a ex:Phone ;
         rdfs:label ?phoneLabel ;
         ex:ram ?ram ;
         ex:rom ?rom .
  
  OPTIONAL {{
    ?phone ex:isSoldAt ?neptunSale .
    ?neptunSale ex:store ex:Neptun ;
                ex:hasPrice ?neptunPrice ;
                ex:hasURL ?neptunURL .
  }}
  
  OPTIONAL {{
    ?phone ex:isSoldAt ?anhochSale .
    ?anhochSale ex:store ex:Anhoch ;
                ex:hasPrice ?anhochPrice ;
                ex:hasURL ?anhochURL .
  }}
  
  FILTER (BOUND(?neptunPrice) && BOUND(?anhochPrice) && ?anhochPrice < ?neptunPrice)
}}

Q: {query_text}
A:
"""


            # Generate the SPARQL query using Gemini
            model = GenerativeModel("gemini-2.5-flash")
            response = model.generate_content(
                prompt,
                safety_settings={
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                }
            )
            
            # Check for a valid text response from the model
            if not response.text:
                return JsonResponse({"error": "Gemini model returned an empty response."}, status=500)
                
            sparql_query = response.text.strip()
            
            # Additional check to ensure the response is a query and not something else
            if not sparql_query.startswith("PREFIX") and not sparql_query.startswith("SELECT") and not sparql_query.startswith("ASK") and not sparql_query.startswith("CONSTRUCT"):
                return JsonResponse({"error": f"Gemini model returned an invalid SPARQL query. Response: {sparql_query}"}, status=500)

            # Load the Turtle file and run the query
            g = Graph()
            
            # Bind the prefixes to the graph to resolve the "Unknown namespace prefix" error
            g.bind("phones", "http://www.semanticweb.org/mkuzmanoska/ontologies/2023/8/untitled-ontology-40/")
            g.bind("rdf", "http://www.w3.org/1999/02/22-rdf-syntax-ns#")
            g.bind("ex", "http://localhost:8990/phones#")


            try:
                g.parse("phones_ontology_second.ttl", format="turtle")
            except FileNotFoundError:
                return JsonResponse({"error": "phones_ontology.ttl not found. Please ensure it is in the same directory as views.py."}, status=500)
            
            results = []
            query_type = "table"  # Default visualization

            try:
                query_lower = sparql_query.lower()
                if query_lower.startswith("select") and "count(" in query_lower:
                    query_type = "count"
                elif query_lower.startswith("select") and ("anhochprice" in query_lower and "neptunprice" in query_lower):
                    query_type = "comparison"
                # You can add more heuristics for other types

                for row in g.query(sparql_query):
                    result_dict = {}
                    for var, val in row.asdict().items():
                        result_dict[str(var)] = str(val) if not isinstance(val, Literal) else val.toPython()
                    results.append(result_dict)
            except Exception as query_e:
                return JsonResponse({
                    "error": f"Error executing the generated SPARQL query. Please try a different phrasing. Details: {str(query_e)}",
                    "sparql_query": sparql_query
                }, status=500)

            # Return the JSON data, SPARQL query, and visualization type
            return JsonResponse({
                "results": results,
                "sparql_query": sparql_query,
                "visualization": query_type
            }, safe=False)
            
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)
        except Exception as e:
            # Catch all other exceptions and return a helpful error message
            return JsonResponse({"error": f"An unexpected error occurred on the server: {str(e)}"}, status=500)
    
    # If the request method is not POST, return a 405 Method Not Allowed error
    return JsonResponse({"error": "Method not allowed"}, status=405)