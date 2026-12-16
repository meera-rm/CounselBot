# RBAC Reference: Articles, Links, and Key Code

These are the sources reviewed for the CounselBot access control build. Code blocks are short excerpts of the pattern each source shows. For the full code, open the source link.

## Google AI overview: vector DB pre-filtering (Option 1)

Source: Google AI overview (pasted, not a web link)

Key idea: check permissions before the vector search, not after.

```python
def build_authorized_chunks(user, all_chunks):
    allowed_types = ROLE_ALLOWED_DOC_TYPES.get(user.role, set())
    authorized = []
    for chunk in all_chunks:
        if chunk.doc_type not in allowed_types:   # role-level check
            continue
        if chunk.matter_id in user.walled_off_matters:
            continue
        authorized.append(chunk)
    return authorized
```

Note: the `get_vector_db_filter` example uses pseudo-syntax (`$in`, `$nin`). Use the Qdrant client's `MatchAny` and `MatchValue` instead, and use the manifest fields `collection`, `access_roles`, and `matter_id`.

## Google AI overview: OpenFGA model (not used for this project)

Source: Google AI overview (pasted)

```
type document
  relations
    define parent_matter: [matter]
    define allowed_role: [role#assignee]
    define can_read: allowed_role and can_access_matter from parent_matter
```

Not used. Mention it in the README as a production direction only.

## Securing FastAPI the Right Way: OAuth2, JWT, and Role-Based Access

Source: https://medium.com/@bhagyarana80/securing-fastapi-the-right-way-oauth2-jwt-and-role-based-access-454d97d720ef

No code was retrieved from this page. Summary of what it covers:

- Token expiry set to 30 minutes.
- Role read from the decoded token.
- Uses `python-jose`, not PyJWT.
- Hard-coded placeholder secret (do not copy).
- No password hashing or login flow shown.

## Build JWT Auth in FastAPI with Secure Login & Role-Based Access (in 15 Minutes)

Source: https://medium.com/@bhagyarana80/build-jwt-auth-in-fastapi-with-secure-login-role-based-access-in-15-minutes-86b43cab3d89

The page could not be fetched. The pasted text covers the login flow. Key excerpts:

```python
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str):
    return pwd_context.hash(password)

def verify_password(plain, hashed):
    return pwd_context.verify(plain, hashed)
```

```python
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    email = payload.get("sub")
    user = db.query(User).filter(User.email == email).first()
    return user   # role comes from the database, not the token
```

Do not copy: the hard-coded `SECRET_KEY`, `datetime.utcnow()`, and the email-based login (the brief uses usernames).

## How I Built a Role-Based Access Control System with FastAPI and Pydantic

Source: pasted article (Bhagya Rana, July 16, 2025). No URL was provided.

```python
from enum import Enum
from pydantic import BaseModel

class Role(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"

class User(BaseModel):
    username: str
    role: Role
```

Do not copy: the fake `"admin-token"` check, and the route-level `role_required` guard, which does not protect documents in `/chat`.

## PyJWT example with frozen UserContext

Source: pasted code (author not shown)

```python
import jwt
from dataclasses import dataclass

@dataclass(frozen=True)
class UserContext:
    user_id: str
    role: str
    matters: frozenset[str]

def create_access_token(user_id, role, matters):
    payload = {"sub": user_id, "role": role, "matters": matters, "exp": expire}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

# In get_current_user_context:
payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
return UserContext(user_id=payload["sub"], role=payload["role"], matters=frozenset(payload["matters"]))
```

Do not copy: the placeholder `SECRET_KEY`, the `allowed_roles` filter (wrong field name, drops `NONE`), and returning the filter in the response.

## RBAC in RAG (Shrey Agarwal)

Source: https://medium.com/@versatile_umber_ant_241/implementing-role-based-access-control-in-rag-de4a4e129215 (the pasted article is by a different author with the same title, so check the source)

Key idea: tag each chunk with its allowed roles at ingestion.

```python
text_files = {
    "doc1.txt": ["E"],
    "doc2.txt": ["E", "S"],
    "doc3.txt": ["S"],
}

for doc in documents:
    doc.metadata["role"] = text_files[doc.metadata["source"]]
```

Do not copy: the bit-mask role encoding, the role number stored in the embedding, and the post-retrieval filter, which the brief rules out.

## GitHub: Implementing Role-Based Access Control in RAG (saurabh-itg)

Source: https://github.com/saurabh-itg/Implementing-Role-Based-Access-Control-in-RAG

No code was retrieved. Summary:

- Filters applied at the retrieval layer, using ChromaDB `where` filters built from the caller's role.
- Uses a clearance hierarchy and `tenant_id`, not per-matter access.
- Shared demo password and in-memory user store (both listed as weaknesses in the repo).

## Additional links (not opened)

- AWS RAG Authorization Architecture Guide: https://aws.amazon.com/blogs/security/authorizing-access-to-data-with-rag-implementations/
- Tweag OpenFGA Tutorial Repository (not used for this project): https://github.com/tweag/OpenFGA_tutorial
- LuMay AI Legal AI Ethical Walls Guide (background for the README): https://www.lumay.ai/blogs/legal-ai-ethical-walls-matter-access

## Recommended official references

- FastAPI security tutorial: https://fastapi.tiangolo.com/tutorial/security/
- PyJWT documentation: https://pyjwt.readthedocs.io/
- OWASP FastAPI Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/FastAPI_Security_Cheat_Sheet.html
- Qdrant filtering documentation: https://qdrant.tech/documentation/concepts/filtering/


























# https://medium.com/@bhagyarana80/build-jwt-auth-in-fastapi-with-secure-login-role-based-access-in-15-minutes-86b43cab3d89
# bhagya rana in 15 minutes

Build JWT Auth in FastAPI with Secure Login & Role-Based Access (in 15 Minutes)
Bhagya Rana
Bhagya Rana

Following
3 min read
·
Jun 29, 2025





Add login, password hashing, JWT tokens, and user roles to your FastAPI app — the right way.

Press enter or click to view image in full size

You will learn FastAPI JWT Auth, FastAPI login example, secure FastAPI authentication, Python JWT tutorial, FastAPI role-based access

🔑 Introduction: Why JWT?
So far, you’ve built a working FastAPI app with a PostgreSQL backend. But to make it production-grade, you need authentication — to secure endpoints, manage users, and control access.

JWT (JSON Web Tokens) offer a stateless, scalable way to authenticate users. With FastAPI’s native async support and Pydantic models, adding JWT is clean, simple, and powerful.

Let’s build:

User registration with password hashing
Login with token generation
Role-based access (e.g., admin, user)
Protected routes using JWT
All done securely. Let’s go.

🧱 Step 1: Install Auth Dependencies
Activate your virtualenv and run:

pip install python-jose[cryptography] passlib[bcrypt]
python-jose handles JWT encoding/decoding.
passlib handles password hashing securely.
🔐 Step 2: Update the User Model (Add Password + Role)
In models.py, add two fields:

from sqlalchemy import Column, Integer, String
from database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    role = Column(String, default="user")
Run Alembic migration or recreate the DB schema.

🔑 Step 3: Auth Utility Functions
auth.py

from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta

SECRET_KEY = "yoursecretkey"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
def hash_password(password: str):
    return pwd_context.hash(password)
def verify_password(plain, hashed):
    return pwd_context.verify(plain, hashed)
def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
📥 Step 4: Register and Login Endpoints
In main.py, add:

from fastapi import Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from auth import hash_password, verify_password, create_access_token, ACCESS_TOKEN_EXPIRE_MINUTES
from models import User
from database import get_db
from datetime import timedelta

class UserCreate(BaseModel):
    name: str
    email: str
    password: str
class Token(BaseModel):
    access_token: str
    token_type: str
@app.post("/register", response_model=Token)
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    hashed = hash_password(user.password)
    new_user = User(name=user.name, email=user.email, hashed_password=hashed)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    token = create_access_token({"sub": new_user.email})
    return {"access_token": token, "token_type": "bearer"}
class Login(BaseModel):
    email: str
    password: str
@app.post("/login", response_model=Token)
def login(user: Login, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == user.email).first()
    if not db_user or not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token({"sub": db_user.email}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    return {"access_token": token, "token_type": "bearer"}
🔐 Step 5: Protect Routes with JWT
Add this function to decode and validate tokens:

from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Token payload invalid")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token invalid")
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user
Now protect any route like this:

@app.get("/me")
def read_me(current_user: User = Depends(get_current_user)):
    return {"user": current_user.email, "role": current_user.role}
🧠 Bonus: Role-Based Access Control
Add this decorator to check for admin role:

def require_role(role: str):
    def decorator(user: User = Depends(get_current_user)):
        if user.role != role:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user
    return decorator

@app.get("/admin")
def read_admin_data(current_user: User = Depends(require_role("admin"))):
    return {"secret": "Only admins can see this."}
🚀 Final Test
Run your server:

uvicorn main:app --reload
Try:

Register
Login to get token
Use Swagger UI to authorize and test /me and /admin
🔐 Only users with "role": "admin" can access /admin.

📌 Summary
You now have:

🔐 Secure password storage
🔑 JWT token authentication
🎭 Role-based route protection


## How I Built a Role-Based Access Control System with FastAPI and Pydantic
From Login to Permissions: A Real-World RBAC Implementation Using Dependency Injection and Clean Authorization Logic

Bhagya rana



Press enter or click to view image in full size

Building modern APIs isn’t just about endpoints — it’s about access control, security, and scaling the right privileges to the right users. When I was building a backend service with FastAPI, I needed to implement Role-Based Access Control (RBAC) in a clean, scalable, and Pythonic way.

In this article, I’ll walk you through how I built a robust RBAC system using FastAPI, Pydantic, and dependency injection, showing how to restrict access to routes based on user roles like admin, editor, and viewer.

🚀 Why Role-Based Access Control?
RBAC isn’t just a buzzword — it’s a necessity when:

Different users need different access levels (e.g., Admin vs. Normal User)
Your app scales beyond a single-user type
You want to centralize and simplify permission logic
🧱 Tech Stack
FastAPI: For building high-performance APIs with async support
Pydantic: For data validation and role enforcement through models
JWT (JSON Web Tokens): For stateless user authentication
OAuth2PasswordBearer: For token-based authentication
Dependency Injection: For injecting user roles/permissions cleanly
🧩 Step 1: Define User Roles with Enums
Let’s start by defining our roles using Python’s Enum:

from enum import Enum

class Role(str, Enum):
    ADMIN = "admin"
    EDITOR = "editor"
    VIEWER = "viewer"
This allows Pydantic and FastAPI to validate role values strictly and cleanly.

🧍‍♂️ Step 2: Create the Pydantic User Model
We define our user schema (simulated from decoded JWT):

from pydantic import BaseModel

class User(BaseModel):
    username: str
    role: Role
🔐 Step 3: Simulate a JWT Authentication System
For simplicity, assume you decode the JWT and extract the user’s role. In production, you’d decode tokens securely:

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    # Fake decode
    if token == "admin-token":
        return User(username="admin_user", role=Role.ADMIN)
    elif token == "editor-token":
        return User(username="editor_user", role=Role.EDITOR)
    elif token == "viewer-token":
        return User(username="viewer_user", role=Role.VIEWER)
    else:
        raise HTTPException(status_code=401, detail="Invalid token")
🎯 Step 4: Write Role-Based Dependency
This is where RBAC comes alive. Inject a permission guard using dependency injection:

def role_required(required_roles: list[Role]):
    def wrapper(user: User = Depends(get_current_user)):
        if user.role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied for role: {user.role}"
            )
        return user
    return wrapper
You can now guard routes with any combination of roles.

🛡️ Step 5: Protect Routes
Here’s how you can use Depends to guard endpoints:

from fastapi import FastAPI

app = FastAPI()

@app.get("/admin/dashboard")
def admin_dashboard(user: User = Depends(role_required([Role.ADMIN]))):
    return {"message": f"Welcome to admin dashboard, {user.username}"}

@app.get("/editor/section")
def editor_section(user: User = Depends(role_required([Role.ADMIN, Role.EDITOR]))):
    return {"message": f"Welcome editor {user.username}"}
🧪 Bonus: Test Your Access Logic
Use HTTP clients like Postman, curl, or httpx to test your endpoints with various tokens:

curl -H "Authorization: Bearer admin-token" http://localhost:8000/admin/dashboard
You should get access if your role is valid — and 403 Forbidden otherwise.

🧠 Lessons Learned
FastAPI’s dependency injection is powerful and clean for permission systems.
Pydantic + Enum enforces strong typing for roles.
Abstracting roles as reusable dependencies leads to cleaner route logic.
🔚 Final Thoughts
RBAC is one of the most important architectural decisions in modern backend systems. With FastAPI and Pydantic, you can build a system that’s both clean and secure.

Whether you’re building an internal admin portal or a public-facing multi-user API, this structure sets a solid foundation for managing permissions at scale.

Fastapi

Rbac



## Google ai
## Build the login endpoint so the server takes the user's role and matters from the token for. a rag project role based access token in python


rom dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from passlib.context import CryptContext
from pydantic import BaseModel

# --- Configuration ---
SECRET_KEY = "replace-with-a-strong-random-secret-from-env"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

app = FastAPI(title="Legal RAG Auth & Access Control")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# --- Immutable User Context ---
@dataclass(frozen=True)
class UserContext:
    user_id: str
    role: str
    matters: frozenset[str]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class QueryRequest(BaseModel):
    question: str


# --- Mock User Store (Replace with your DB lookup) ---
FAKE_USERS_DB = {
    "alice@firm.com": {
        "user_id": "usr_101",
        "email": "alice@firm.com",
        "hashed_password": pwd_context.hash("secret123"),
        "role": "paralegal",
        "matters": ["MATTER-001", "MATTER-004"],
    },
    "gc@firm.com": {
        "user_id": "usr_001",
        "email": "gc@firm.com",
        "hashed_password": pwd_context.hash("admin456"),
        "role": "general_counsel",
        "matters": ["MATTER-001", "MATTER-002", "MATTER-003", "MATTER-004"],
    },
}


# --- Helper Functions ---
def create_access_token(user_id: str, role: str, matters: list[str]) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "role": role,
        "matters": matters,  # Encoded directly into token claims
        "exp": expire,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user_context(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> UserContext:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or token expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str | None = payload.get("sub")
        role: str | None = payload.get("role")
        matters: list[str] | None = payload.get("matters")

        if user_id is None or role is None or matters is None:
            raise credentials_exception

        # Convert matters to a frozenset for fast O(1) lookups and immutability
        return UserContext(
            user_id=user_id,
            role=role,
            matters=frozenset(matters),
        )
    except jwt.PyJWTError:
        raise credentials_exception


# --- 1. Login Endpoint (Issues the Token) ---
@app.post("/login", response_model=TokenResponse)
def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = FAKE_USERS_DB.get(form_data.username)
    if not user or not pwd_context.verify(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        user_id=user["user_id"],
        role=user["role"],
        matters=user["matters"],
    )
    return TokenResponse(access_token=access_token, token_type="bearer")


# --- 2. Protected RAG Query Endpoint (Reads Role & Matters from Token) ---
@app.post("/rag/query")
def query_rag(
    request: QueryRequest,
    user: Annotated[UserContext, Depends(get_current_user_context)],
):
    # The server extracts `user.role` and `user.matters` strictly from the verified JWT.
    # Pass these directly into your vector store metadata filter before retrieval.
    retrieval_filter = {
        "allowed_roles": {"$in": [user.role]},
        "matter_id": {"$in": list(user.matters)},
    }

    return {
        "user_id": user.user_id,
        "enforced_role": user.role,
        "enforced_matters": list(user.matters),
        "vector_db_filter": retrieval_filter,
        "answer": f"Filtered RAG response for '{request.question}'",
    }





## https://github.com/saurabh-itg/Implementing-Role-Based-Access-Control-in-RAG




## https://medium.com/@versatile_umber_ant_241/implementing-role-based-access-control-in-rag-de4a4e129215

mplementing Role-Based Access Control in RAG
A step-by-step guide
Shrey Agarwal
Shrey Agarwal

Follow
10 min read
·
Sep 9, 2024
18


1





Press enter or click to view image in full size

LLMs are game changers in terms of accessing information. They do have the challenge that company (or private) information is not available to the LLM. Retrieval Augmented Generation (RAG) solves that problem. However, for RAG to be useful in an enterprise, Role-Based Access Control (RBAC) is a must-have. If all company data is shared with everyone in the company, then the system has little practical utility. In this article, I’ll share a step-by-step recipe on how to enable RBAC for RAG. I will also provide code snippets so you can quickly try out a prototype.

Prerequisites
There are some prerequisites you need to have installed on your computer before doing this project:

It is crucial you have langchain, langchain_community, and langchain core installed in your device. To install them, simply type in the respective commands onto your command line in this link: https://python.langchain.com/v0.2/docs/how_to/installation/
You also need to have the FAISS vector database installed. To install it, simply type in the command:
pip install faiss-cpu
You need to download Ollama and have the right LLM installed. Download Ollama for either Mac, Linux, or Windows from here: https://ollama.com/downloadOnce the download is complete, you will need to know how to download and run an LLM. The following link shows the steps to install and perform different tasks with the LLM on the command line: https://github.com/ollama/ollamaTo view a more extensive list of all the models and how much disk space each takes up, you can reference this link: https://ollama.com/libraryIn this example, we use the phi3:mini LLM. To install it on your disk, run the following command:
ollama pull phi3:mini
You can get more information about this specific LLM at this link: https://ollama.com/library/phi3

Key Roles: Engineering (E) and Sales (S)
In our implementation, we’ll focus on only two roles. There is no inherent limitation in the number or roles you can have, and we made this decision just to keep things simple:

‘E’: Engineering role
‘S’: Sales role
These roles will be used to control access to different documents and information within the system. The Engineering role typically has access to technical documents, while the Sales role has access to customer-facing or sales target information. Some documents may be accessible to both roles.

Step 1: Setting Up the Environment
First, let’s set up our environment with the necessary libraries:

from langchain_community.document_loaders import TextLoader
import faiss
import numpy as np
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.llms import Ollama
from langchain.chains import create_retrieval_chain
from langchain_core.prompts import ChatPromptTemplate
from sklearn.metrics.pairwise import cosine_similarity
These libraries provide the foundation for document loading, text processing, embedding generation, vector storage, and similarity calculations.

Step 2: Loading and Processing Documents
Let us first define the documents we will use. The documents themselves are trivial but the content is less important as we are not trying to prove if RAG works, but instead how access control works with RAG. The sample documents (doc1.txt, doc2.txt, doc3.txt, and doc4.txt) we are using are:

'E'
The core architecture of our solution is a SaaS-enabled engine that leverages machine learning and generative AI.
'ES'
Our competitors still use outdated technology while we use generative AI. This generative AI is our ticket for higher revenues.
'S'
This year our market outreach focus is on EMEA and LatAm. Our revenue targets are USD 200M.
'E'
The technology renewal is an important priority for us this year. There has been so much change in the available open source, and we should migrate to that at the earliest.
In this step, we load documents and split them into manageable chunks:

docs = []
loader = TextLoader("doc1.txt")
docs.extend(loader.load())
loader = TextLoader("doc2.txt")
docs.extend(loader.load())
loader = TextLoader("doc3.txt")
docs.extend(loader.load())
loader = TextLoader("doc4.txt")
docs.extend(loader.load())

text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
documents = text_splitter.split_documents(docs)
This process involves:

Loading multiple text files using TextLoader.
Extending a list of documents with the content of each file.
Using RecursiveCharacterTextSplitter to break down the documents into smaller, manageable chunks. The chunk_size parameter determines the maximum size of each chunk, while chunk_overlap allows for some context to be maintained between chunks.
Step 3: Defining Access Control
Here, we define the access control for each document, specifying which roles (E or S) can access them:

text_files = {
    "doc1.txt": ["E"],
    "doc2.txt": ["E", "S"],
    "doc3.txt": ["S"],
    "doc4.txt": ["E"],
}

for doc in documents:
    doc.metadata["role"] = text_files[doc.metadata["source"]]
This step involves:

Creating a dictionary (text_files) that maps each document to the roles that can access it.
Iterating through all document chunks and assigning the appropriate role(s) to each chunk’s metadata.
This ensures that each document chunk carries its associated roles in the metadata, which will be crucial for enforcing access control later.
Step 4: Creating Embeddings
Now, we create embeddings for our documents and incorporate the role information associated with the document. This is a crucial step. Several things to note here. We are using numerical value for roles, 1 for ‘E’ and 2 for ‘S’, thus 3 would be ‘E’ and ‘S’. Think of binary representation. No role is 00, ‘E’ is 01, ‘S’ is 10, and both ‘E’ and ‘S’ is 11. This makes matching the roles a breeze when doing bitwise AND operation later. If you have n roles, there will be n bits in play.

The approach we are taking with role assignment is at the embedding level. We take each embedding and explicitly add another column at the end for the role information.

embedding_model = OllamaEmbeddings(model="phi3:mini")
embedding_vectors = []

for doc in documents:
    embedding = embedding_model.embed_query(doc.page_content)
    role_value = 0
    if "E" in doc.metadata["role"]:
        role_value += 1
    if "S" in doc.metadata["role"]:
        role_value += 2
    extended_vector = np.concatenate([embedding, [role_value]])
    embedding_vectors.append(extended_vector)

embedding_array = np.array(embedding_vectors)
This process includes:

Initializing the OllamaEmbeddings model for generating embeddings.
For each document chunk:
Generating an embedding for the document content.
Encoding the role information into a numerical value:
‘E’ (Engineering) is encoded as 1
‘S’ (Sales) is encoded as 2
Both ‘E’ and ‘S’ would be encoded as 3 (1 + 2)
Concatenating the embedding with the role value to create an extended vector.
Storing all extended vectors (embeddings + role information) in a NumPy array.
This approach allows us to incorporate role information directly into the vector representation of each document chunk.

Step 5: Setting Up FAISS Index
We use FAISS to create an efficient index for our embeddings:

embedding_dim = len(embedding_vectors[0]) - 1
index = faiss.IndexFlatL2(embedding_dim + 1)
index.add(embedding_array)
This step involves:

Calculating the embedding dimension (subtracting 1 to account for the role metadata).
Initializing a FAISS index with the embedding dimension plus 1 (for role metadata).
Adding all embeddings (including role metadata) to the FAISS index.
FAISS provides efficient similarity search capabilities, which will be crucial for retrieving relevant documents based on user queries.

Step 6: Implementing the MetadataFAISSRetriever
Now, we create a custom retriever that incorporates RBAC:

class MetadataFAISSRetriever:
    def __init__(self, index, embedding_model, documents):
        self.index = index
        self.embedding_model = embedding_model
        self.documents = documents
    
    def retrieve(self, query, user_role):
        query_embedding = self.embedding_model.embed_query(query)
        
        if user_role == "E":
            query_role_value = int(format(1, '016b'), 2)
        elif user_role == "S":
            query_role_value = int(format(2, '016b'), 2)
        else:
            query_role_value = int(format(3, '016b'), 2)
        
        query_vector = np.concatenate([query_embedding, [query_role_value]])
        distances, indices = self.index.search(query_vector.reshape(1, embedding_dim + 1), k=5)
        
        retrieved_docs = []
        for i in indices[0]:
            if i < len(self.documents):
                doc_role_value = 0
                if "E" in self.documents[i].metadata["role"]:
                    doc_role_value += int(format(1, '016b'), 2)
                if "S" in self.documents[i].metadata["role"]:
                    doc_role_value += int(format(2, '016b'), 2)
                if query_role_value & doc_role_value:
                    retrieved_docs.append(self.documents[i])
        
        return retrieved_docs

   def score_documents(self, query, retrieved_docs):
        query_embedding = np.array(self.embedding_model.embed_query(query)).reshape(1, -1)
        
        doc_embeddings = []
        for doc in retrieved_docs:
            doc_embedding = np.array(self.embedding_model.embed_query(doc.page_content))
            doc_embeddings.append(doc_embedding)
        doc_embeddings = np.array(doc_embeddings)
        
        similarities = cosine_similarity(query_embedding, doc_embeddings).flatten()
        scored_docs = [(doc, similarity) for doc, similarity in zip(retrieved_docs, similarities)]
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        
        top_docs = [doc for doc, _ in scored_docs[:10]]
        return top_docs
This custom retriever class performs several key functions:

Encodes the user’s role into a binary value.
Performs a similarity search using FAISS, considering both content and role.
Filters documents based on role-based access using bitwise operations.
Scores and ranks retrieved documents based on cosine similarity.
The retrieve method ensures that only documents accessible to the user's role are returned, while the score_documents method provides a ranking of the most relevant documents.

Step 7: Instantiate a Custom Retriever
We need to create a custom retriever by instantiating an instance of our MetadataFAISSRetriever class:

retriever = MetadataFAISSRetriever(index, embedding_model, documents)
Step 8: Use Case Setup and Role-based Message Generation
Let’s create a sample use and set up the role specific message that will be used in our prompt:

user_role = 'E'  # Current user's role
query = "What is the core architecture of our solution?"

if user_role == 'S':
    role_str = "Role: ['S'], so you are in Sales."
elif user_role == 'E':
    role_str = "Role: ['E'], so you are in Engineering."
This step requires several parts:

Assign the user role as either “E” (Engineering) or “S” (Sales). In this case, the user role is set to “E”
Define a query which is typically a question. In this case, the query is “What is the core architecture of our solution?”
Depending on the user role, a role specific message gets generated.
Step 9: Setting Up the LLM and Prompt
Let’s set up our LLM and create a prompt template:

llm = Ollama(model="phi3:mini", temperature=0.0)
promptList = []
promptPart1 = """
You are a system designed to provide information based on documents available to either the engineering team, the sales team, or both. Your task is to answer the user's question using only the context provided from the documents.
"""
promptPart2 = """
Ensure that:
1. If the relevant document(s) are accessible to the user's role, provide only the information directly from the document(s) that answers the query. Do not include any additional context or details that are not present in the document(s).
2. If the relevant document(s) are not accessible to the user's role, strictly state: 'Sorry, I can't share this information as you do not have access.'
3. Avoid adding any extra details, speculative information, prior content, or context beyond what is directly contained in the document(s).
4. If the document is accessible by multiple roles, validate access accordingly, but do not infer or combine roles.

**Important**
- Provide a response that is solely based on the document content relevant to the query.
- Exclude any information that is not present in the document(s) provided.
<context>
{context}
</context>
Question: {input}
"""
promptList.append (promptPart1)
promptList.append (role_str)
promptList.append (promptPart2)
finalPrompt = "".join (promptList)
prompt = ChatPromptTemplate.from_template (finalPrompt)
This step involves:

Initializing the Ollama LLM with a specific model and temperature setting.
Creating a detailed prompt template that guides the LLM’s behavior, ensuring it respects role-based access control and only provides information from accessible documents.
Step 10: Creating the Document Chain
Now, we create a document chain that will process our retrieved documents:

from langchain.chains.combine_documents import create_stuff_documents_chain
document_chain = create_stuff_documents_chain(llm, prompt)
This chain combines the LLM with our custom prompt, creating a pipeline for processing retrieved documents and generating responses.

Step 11: Putting It all Together
Finally, let’s use our implementation to answer a query:

retrieved_docs = retriever.retrieve(query, user_role)
most_relevant_docs = retriever.score_documents(query, retrieved_docs)

response = document_chain.invoke({"input": query, "context": most_relevant_docs})

print(response)
This final step demonstrates how to use the entire system:

Retrieve relevant documents based on the query and user role.
Score and select the most relevant documents.
Generate a response using the document chain, ensuring role-based access control.
After running all the steps, the output was:

The core architecture of our solution is a SaaS enabled engine that leverages machine learning and generative AI.
If someone with a sales role (S) tries to access this same information, the output comes out to be:

Sorry, I can't share this information as you do not have access to it in my current context.
We changed the user_role variable from Engineering (E) to Sales S and then reran steps 8 to 11.

Updating Document Content and Roles
for i, doc in enumerate(documents):
    file_name = doc.metadata['source']
    
    # Reload the document using TextLoader
    loader = TextLoader(file_name)
    new_documents = loader.load()
    new_content = new_documents[0].page_content
    # Determine the new role value
    new_role_value = 0
    roles = text_files.get(file_name, '')
    if "E" in roles:
        new_role_value += 1
    if "S" in roles:
        new_role_value += 2
    # Check if the content or role has changed compared to the existing state
    current_embedding = embedding_model.embed_query(new_content)
    extended_vector = np.concatenate([current_embedding, [new_role_value]])
    extended_vector = np.array(extended_vector, dtype=np.float32)  # Ensure the type is float32
    if (i < len(embedding_vectors) and 
        not np.array_equal(embedding_vectors[i], extended_vector)):
        # Update the embedding in the list
        if i < len(embedding_vectors):
            embedding_vectors[i] = extended_vector
        else:
            embedding_vectors.append(extended_vector)
        # Rebuild the entire index
        index.reset()
        index.add(np.array(embedding_vectors, dtype=np.float32))
    else:
        print(f"No changes detected for document chunk {i}.")
These are the steps to follow should a document content or role need to be updated:

For each document, reload the document from the file using TextLoader, extract the new contents and recalculate the role values
Generate a new embedding using the embedding_model for the new document content and concatenate the role information
Detect if there was a change by checking if the new embedding differs from the current embedding. If there is a change, then update the embedding_vectors list with the new embedding for that document, reset the FAISS index, and add the updated embedding to ensure that changes are reflected.
Any time a change is made to a document in terms of permissions or content, rerun the code starting from the cell above and then rerun steps 6 to 11. This updates the relevant embeddings for only the modified document within the FAISS Index.

Conclusion
By implementing RBAC in our RAG system, we’ve created a secure and efficient way to retrieve and present information based on user roles (Engineering ‘E’ and Sales ‘S’). This approach ensures that sensitive data remains protected while still providing easy access to information to authorized users. The overall process combines FAISS-based retrieval, role-based access control, and LLM-powered natural language generation to create a system that answers user queries based strictly on accessible documents. The retrieval process ensures only documents accessible to the user’s role (E or S) are fetched, the scoring process makes sure that only the most relevant documents are used to answer the query, and the prompt in the LLM ensures that the response generated remains confined solely to the content of the documents without adding any extraneous details. Remember to regularly update your document database and access control rules to maintain the system’s effectiveness and security. With this implementation, you can confidently deploy a RAG system that respects data access boundaries in your organization, specifically tailored to the needs of your Engineering and Sales teams.

Rbac

Rbac Access Control





# googleAI
# Build the login endpoint so the server takes the user's role and matters from the token for. arag project rolebased access token


from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from passlib.context import CryptContext
from pydantic import BaseModel

# --- Configuration ---
SECRET_KEY = "replace-with-a-strong-random-secret-from-env"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

app = FastAPI(title="Legal RAG Auth & Access Control")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")


# --- Immutable User Context ---
@dataclass(frozen=True)
class UserContext:
    user_id: str
    role: str
    matters: frozenset[str]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


class QueryRequest(BaseModel):
    question: str


# --- Mock User Store (Replace with your DB lookup) ---
FAKE_USERS_DB = {
    "alice@firm.com": {
        "user_id": "usr_101",
        "email": "alice@firm.com",
        "hashed_password": pwd_context.hash("secret123"),
        "role": "paralegal",
        "matters": ["MATTER-001", "MATTER-004"],
    },
    "gc@firm.com": {
        "user_id": "usr_001",
        "email": "gc@firm.com",
        "hashed_password": pwd_context.hash("admin456"),
        "role": "general_counsel",
        "matters": ["MATTER-001", "MATTER-002", "MATTER-003", "MATTER-004"],
    },
}


# --- Helper Functions ---
def create_access_token(user_id: str, role: str, matters: list[str]) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "role": role,
        "matters": matters,  # Encoded directly into token claims
        "exp": expire,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user_context(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> UserContext:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or token expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str | None = payload.get("sub")
        role: str | None = payload.get("role")
        matters: list[str] | None = payload.get("matters")

        if user_id is None or role is None or matters is None:
            raise credentials_exception

        # Convert matters to a frozenset for fast O(1) lookups and immutability
        return UserContext(
            user_id=user_id,
            role=role,
            matters=frozenset(matters),
        )
    except jwt.PyJWTError:
        raise credentials_exception


# --- 1. Login Endpoint (Issues the Token) ---
@app.post("/login", response_model=TokenResponse)
def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = FAKE_USERS_DB.get(form_data.username)
    if not user or not pwd_context.verify(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        user_id=user["user_id"],
        role=user["role"],
        matters=user["matters"],
    )
    return TokenResponse(access_token=access_token, token_type="bearer")


# --- 2. Protected RAG Query Endpoint (Reads Role & Matters from Token) ---
@app.post("/rag/query")
def query_rag(
    request: QueryRequest,
    user: Annotated[UserContext, Depends(get_current_user_context)],
):
    # The server extracts `user.role` and `user.matters` strictly from the verified JWT.
    # Pass these directly into your vector store metadata filter before retrieval.
    retrieval_filter = {
        "allowed_roles": {"$in": [user.role]},
        "matter_id": {"$in": list(user.matters)},
    }

    return {
        "user_id": user.user_id,
        "enforced_role": user.role,
        "enforced_matters": list(user.matters),
        "vector_db_filter": retrieval_filter,
        "answer": f"Filtered RAG response for '{request.question}'",
    }
