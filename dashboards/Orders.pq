// Set ReportsFolder to the full local reports directory (no trailing slash).
let
    Source = Csv.Document(File.Contents(ReportsFolder & "/Orders.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"order_id", type text}, {"purchase_date", type date},
        {"expected_brl", Currency.Type}, {"paid_brl", Currency.Type}, {"gap_brl", Currency.Type},
        {"delay_days", Int64.Type}, {"customer_orders", Int64.Type}}, "en-US")
in
    Typed
