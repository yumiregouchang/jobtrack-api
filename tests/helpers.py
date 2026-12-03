"""Shared test data and helpers."""

VALID = {
    "company": "Nokia",
    "role": "Summer Trainee, SW R&D",
    "location": "Espoo",
    "url": "https://jobs.example.com/nokia/123",
    "source": "LinkedIn",
    "notes": "Mentions pytest and Robot Framework",
}


def create(client, **changes):
    """Create an application through the API and return the response JSON."""
    response = client.post("/applications", json={**VALID, **changes})
    assert response.status_code == 201, response.text
    return response.json()
