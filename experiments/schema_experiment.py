import json

from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction


def main() -> None:
    schema = InvoiceExtraction.model_json_schema()

    print(json.dumps(schema, indent=4))


if __name__ == "__main__":
    main()