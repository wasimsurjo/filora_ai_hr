class DocumentProcessingError(Exception):
    """Custom exception for document processing errors"""
    def __init__(self, message: str="Error processing document"):
        self.message = message
        
        full_message = message
                    
        super().__init__(full_message)
