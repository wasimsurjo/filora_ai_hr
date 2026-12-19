from modules.doc_processor import DocumentProcessor
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    processor = DocumentProcessor()
    parsed_cvs = processor.get_parsed_cv_data('data/sample_cvs')
    logging.debug(parsed_cvs)


if __name__ == "__main__":
    main()
