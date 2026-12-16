// ReportsFolder is a text parameter containing the reports directory.
let
    Source = Csv.Document(File.Contents(ReportsFolder & "/Orders.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Nullable = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue,
        {"expected_brl","paid_brl","gap_brl","delay_days"}),
    Typed = Table.TransformColumnTypes(Nullable, {{"order_id", type text}, {"purchase_date", type date},
        {"status", type text}, {"result", type text}, {"expected_brl", Currency.Type},
        {"paid_brl", Currency.Type}, {"gap_brl", Currency.Type}, {"delay_days", Int64.Type},
        {"customer_orders", Int64.Type}}, "en-US"),
    Checked = if Table.RowCount(Table.Distinct(Typed, {"order_id"})) = Table.RowCount(Typed) then Typed
        else error "Repeated order IDs found. Check the source before refreshing."
in
    Checked
