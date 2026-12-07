-- diagnose: find the bestand rows that violate the proposed lower bound
SELECT id, kilograms, grain FROM mill_silo_stock WHERE kilograms < 0;
