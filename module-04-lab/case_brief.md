# Case brief: outlets indirectly exposed to a supplier's food safety alert (fictional, written for this course)

Veltra Retail, the course's fictional retailer, sells about forty private-label food products. Four contract
manufacturers' plants make them, three distribution centres ship them to 24 stores and 5 franchise partners.
On 20 October 2026 a state food safety authority (fictional) issues an alert on the Guntur unit of Deccan Spice
Mills: lots of red chilli powder from the unit were found with an unpermitted colouring agent, and buyers are to
stop using them pending tests. The alert arrives as a PDF and is read by an extraction model, which records it
with a confidence of 0.93.

No outlet buys from Deccan Spice Mills. An outlet is exposed indirectly: Deccan Spice Mills supplies an ingredient
to a plant, the plant makes products that contain it, and the products are shipped to the outlet.

The head of food safety asks three questions on 1 November 2026:

1. Which plants and products depend on Deccan Spice Mills today?
2. Which outlets received those products in the last 90 days, and which of the products are high-risk?
3. Is there another supplier we have used before for the same ingredient?

The ERP knows vendors by vendor number, and Deccan Spice Mills has two: V-1006 and V-1016, its Guntur unit. The
supplier quality system knows it by a different identifier, QA-3106. Master data links all three to one golden
key, G-SUP-0006. The data is in the course warehouse; setup_lab.py writes the extract this lab loads.
