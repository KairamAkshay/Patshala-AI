import fitz

def create_pdf():
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (50, 50),
        "Foundations of Artificial Intelligence.\n\n"
        "Artificial Intelligence (AI) is the simulation of human intelligence by machines. "
        "It includes learning, reasoning, problem-solving, perception, and language understanding.\n\n"
        "Machine learning (ML) is a core subfield of AI focused on building systems that learn from data, "
        "identify patterns, and make decisions with minimal human intervention. "
        "Supervised learning trains on labeled data, while unsupervised learning discovers patterns in unlabeled data."
    )
    doc.save("../sample.pdf")
    doc.close()
    print("Sample PDF 'sample.pdf' created successfully in the project root!")

if __name__ == "__main__":
    create_pdf()
