
import json
from pathlib import Path

import pandas as pd


def dataframe_to_records(dataframe: pd.DataFrame) -> list:
    """
    Convert DataFrame rows into JSON-compatible records.
    Missing values become None.
    """

    cleaned = dataframe.astype(object).where(
        pd.notna(dataframe),
        None
    )

    return json.loads(
        cleaned.to_json(
            orient="records",
            date_format="iso",
            force_ascii=False
        )
    )


def parse_excel(file_path: str) -> dict:
    """
    Read all sheets from XLSX or XLS files.
    """

    try:
        sheets = pd.read_excel(
            file_path,
            sheet_name=None,
            dtype=object
        )

        results = {}
        text_parts = []

        for sheet_name, dataframe in sheets.items():

            records = dataframe_to_records(dataframe)

            results[sheet_name] = {
                "columns": [
                    str(column)
                    for column in dataframe.columns
                ],
                "row_count": len(dataframe),
                "records": records
            }

            text_parts.append(
                f"Sheet: {sheet_name}\n"
                f"Columns: {', '.join(map(str, dataframe.columns))}\n"
                f"{dataframe.to_string(index=False)}"
            )

        return {
            "file_type": Path(file_path).suffix.lower(),
            "sheet_count": len(sheets),
            "sheets": results,
            "extracted_text": "\n\n".join(text_parts)
        }

    except Exception as exc:
        raise ValueError(
            f"Excel processing failed: {str(exc)}"
        ) from exc


def parse_csv(file_path: str) -> dict:
    """
    Read CSV files with common encoding support.
    """

    dataframe = None

    for encoding in (
        "utf-8-sig",
        "utf-8",
        "cp1252",
        "latin1"
    ):
        try:
            dataframe = pd.read_csv(
                file_path,
                encoding=encoding,
                dtype=object
            )
            break

        except UnicodeDecodeError:
            continue

    if dataframe is None:
        raise ValueError("Unable to decode CSV file.")

    records = dataframe_to_records(dataframe)

    return {
        "file_type": ".csv",
        "row_count": len(dataframe),
        "columns": [
            str(column)
            for column in dataframe.columns
        ],
        "records": records,
        "extracted_text": dataframe.to_string(index=False)
    }
