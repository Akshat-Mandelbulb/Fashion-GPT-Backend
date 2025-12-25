# Fashion GPT Backend

## How to Start Project Server

1. **Install Python 3.10 or above**
   Ensure you have Python 3.10+ installed.

2. **Set up Virtual Environment**

    ```bash
    python -m venv venv

    # Windows
    .\venv\Scripts\activate

    # Linux / macOS
    source venv/bin/activate
    ```

3. **Install Dependencies**

    ```bash
    pip install -r requirements.txt
    ```

4. **Run Server**
    ```bash
    uvicorn main:app --reload --port 8000
    ```
