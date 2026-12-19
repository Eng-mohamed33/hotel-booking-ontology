# Hotel Booking System Ontology

An OWL ontology for hotel booking, built in Protégé for a Knowledge Base Management course project, together with a small local web GUI that reads the ontology and runs SPARQL on it.

The ontology models three fictional hotels in Egypt (Hurghada, Dahab, Alexandria), their rooms and services, and guest bookings. All data is sample data.

## Ontology at a glance

- 13 classes, 9 object properties (two inverse pairs), 13 data properties, 28 individuals
- Defined classes: AvailableRoom, SpaHotel
- Reasoner: HermiT, consistent
- Characteristics: Functional (madeBy, atHotel, inCity, booksRoom), Transitive (locatedIn), Symmetric (adjacentTo)

## Web GUI

    pip install rdflib
    python hotel_gui.py

Opens at http://127.0.0.1:8000 and reads the first .owl file in the same folder.

## Files

- `Hotel Booking.owl`: the ontology (RDF/XML)
- `hotel_gui.py`: local web GUI
