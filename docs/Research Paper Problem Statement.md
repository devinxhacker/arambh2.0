# **Research Proposal: Enhanced Admission Chat Engine (ACE)**

## **1\. Original Problem Statement**

### **Title: RAG-Based Admission Chat Engine for University Admission Assistance**

Students often struggle to obtain accurate, up-to-date admission information because details about eligibility criteria, application deadlines, tuition fees, courses, and entrance examinations are distributed across multiple college websites, admission notices, brochures, and other documents.

Traditional chatbots rely on predefined responses and may fail to answer complex or college-specific questions. Although Retrieval-Augmented Generation (RAG) enables an LLM to retrieve relevant information from external documents before generating an answer, a conventional RAG system can still produce incorrect or misleading responses when its knowledge base contains outdated documents, contradictory information, or insufficient evidence.

The original Admission Chat Engine (ACE) addresses the information-access problem by retrieving admission-related information and generating contextual answers for students.

**The limitation:** Retrieving relevant documents does not necessarily guarantee that the generated answer is correct, current, or supported by reliable evidence.

This limitation motivates the proposed research enhancement.

---

## **2\. Proposed Research Title**

**Temporal and Conflict-Aware Evidence Verification for Reliable RAG-Based University Admission Assistance**

The proposed research retains the existing Admission Chat Engine and enhances its RAG pipeline with two complementary capabilities:

1. **Temporal and conflict-aware retrieval:** Identifying outdated information and detecting contradictions between admission documents.  
2. **Neural evidence verification:** Verifying whether generated answers are supported by retrieved evidence before presenting them to students.

The objective is to make ACE more reliable without changing its core purpose, application domain, or existing user-facing functionality.

## **3\. Proposed Problem Statement**

**Proposed problem statement for the research paper**

Existing Retrieval-Augmented Generation (RAG)-based admission chatbots can retrieve relevant information from college documents but may still generate inaccurate answers when the knowledge base contains outdated admission information, contradictory statements, or insufficient supporting evidence. Conventional RAG pipelines do not necessarily verify whether retrieved information is applicable to the requested admission cycle or whether every factual claim in the generated response is supported by reliable sources.

This research proposes a **Temporal and Conflict-Aware Evidence Verification Framework** for the existing Admission Chat Engine. The framework combines admission-cycle-aware information retrieval, source-aware conflict detection, and neural evidence verification to improve the reliability of generated responses. It aims to identify outdated information, detect contradictions across documents, verify generated claims against retrieved evidence, and abstain from providing definitive answers when the available evidence is insufficient or unresolved.

The proposed framework will be evaluated against a conventional RAG baseline to measure its impact on answer accuracy, evidence consistency, conflict detection, citation correctness, and response latency.

---

# **4\. Proposed Solution: How the Enhanced ACE Will Work**

The key idea is simple:

**Instead of allowing ACE to retrieve documents and immediately generate an answer, introduce an intelligent verification pipeline that checks whether the information is current, consistent, and supported by evidence.**

Let's understand the proposed system using a practical example.

### **Example problem**

A student asks:

"What is the application deadline for Computer Engineering at College X for the 2027 admission cycle?"

Suppose the knowledge base contains three documents:

| Document | Information | Status |
| ----- | ----- | ----- |
| Document A | Application deadline: 15 July 2026 | Official notice for the 2026 cycle |
| Document B | Application deadline: 15 August 2027 | Official notice for the 2027 cycle |
| Document C | Application deadline: 15 July | An older webpage with no clearly specified year |

A conventional RAG system might retrieve these documents together and generate an incorrect or ambiguous answer.

The proposed ACE should identify the requested admission cycle, assess the applicability and authority of each source, detect conflicting claims, and verify the final answer against the evidence.

If the 2027 deadline is supported by a verified official notice, ACE can provide that answer with a citation. If the evidence remains ambiguous, it should explain that the deadline could not be reliably confirmed.

**Important:** The dates above are hypothetical examples illustrating the proposed methodology.

## **5\. Detailed Proposed Methodology**

The proposed framework consists of seven stages.

### **Stage 1: Admission Document Collection and Temporal Metadata**

**Objective:** Organize admission information so that the system can distinguish between current, historical, and potentially outdated information.

The existing knowledge base would be retained, but each document would be associated with relevant metadata.

Proposed metadata includes:

* College and course name.  
* Admission cycle or academic year.  
* Document publication date.  
* Effective date and expiration date, where available.  
* Source type, such as an official admission notice or college webpage.  
* Verification status and source URL.

**Example:**

A document containing the eligibility criteria for the 2026 admission cycle should not automatically be treated as applicable to the 2027 cycle.

The system should use explicit admission-cycle and validity information wherever possible. Publication date alone is not sufficient to establish whether a document is valid.

**Expected benefit:** Better organization of admission information and more reliable identification of applicable documents.

### **Stage 2: Temporal and Context-Aware Retrieval**

**Objective:** Retrieve information that is relevant to the student's question and applicable to the requested admission cycle.

The system first identifies the college, course, admission cycle, and information category mentioned in the query.

It then retrieves relevant documents using a combination of:

* Semantic vector retrieval.  
* Keyword-based retrieval.  
* Optional cross-encoder reranking.

The retrieved documents are assessed for their temporal applicability.

For example, when a student asks about 2027 admissions, information explicitly associated with the 2026 cycle should not automatically be treated as current.

Historical documents may still be useful for context, but they should be distinguished from documents applicable to the requested cycle.

**Expected benefit:** Reduce errors caused by retrieving semantically relevant but temporally inappropriate information.

### **Stage 3: Source-Aware Conflict Detection**

**Objective:** Identify contradictions between retrieved admission statements.

The system extracts relevant factual claims from the retrieved documents and compares claims referring to the same college, course, admission cycle, and attribute.

For example:

* Source A: The minimum eligibility requirement is 60%.  
* Source B: The minimum eligibility requirement is 65%.

If both statements concern the same program and admission cycle, they represent a potential contradiction.

A Natural Language Inference (NLI) model can classify pairs of statements as:

1. **Entailment:** One statement supports or is consistent with the other.  
2. **Contradiction:** The statements disagree.  
3. **Neutral:** The statements do not establish whether they agree or disagree.

The system then evaluates the conflict using source authority, verification status, temporal applicability, and the context of the documents.

A newer document should not automatically override an older one. For example, a recent unofficial blog should not necessarily outrank a verified official admission notice.

If the system cannot reliably resolve a contradiction, it should preserve that uncertainty for the next stage.

**Expected benefit:** Reduce the risk of generating answers from conflicting or incorrectly prioritized information.

### **Stage 4: Neural Evidence Verification**

**Objective:** Verify whether the generated answer is supported by the retrieved documents.

This is the second major enhancement, complementing temporal and conflict-aware retrieval.

After retrieval and conflict analysis, the LLM generates a preliminary answer based on the selected evidence.

The system then breaks the answer into individual factual claims.

For example, consider the answer:

"College X requires at least 60% in the qualifying examination, and its application deadline is 15 August 2027."

This answer contains two claims:

* Claim 1: The minimum qualifying-examination requirement is 60%.  
* Claim 2: The application deadline is 15 August 2027\.

Each claim is checked against the supporting documents using an NLI model or another suitable evidence-verification approach.

The verification process determines whether a claim is:

* Supported by the evidence.  
* Contradicted by the evidence.  
* Unsupported because the evidence does not establish the claim.

If a claim is contradicted or unsupported, the system attempts to correct the answer using verified evidence.

If the necessary information remains unavailable, the system should abstain from giving a definitive answer.

**Expected benefit:** Reduce unsupported claims and improve the factual reliability of generated responses.

### **Stage 5: Evidence-Grounded Answer Generation**

**Objective:** Generate a final response based on verified information.

The final answer is generated using the evidence that survives the retrieval, temporal filtering, conflict analysis, and verification stages.

The answer should:

* Directly address the student's question.  
* Identify the relevant admission cycle.  
* Include citations to supporting documents.  
* Distinguish confirmed facts from unresolved uncertainty.  
* Avoid unsupported assumptions.

For example:

"The official admission notice for the 2027 cycle lists 15 August 2027 as the application deadline. Please refer to the cited notice for confirmation."

If two equally authoritative sources disagree and the conflict cannot be resolved, ACE should communicate that discrepancy instead of choosing one deadline without justification.

**Expected benefit:** Improve transparency, traceability, and trustworthiness.

### **Stage 6: Citation Validation and Final Response**

**Objective:** Ensure that citations genuinely support the claims they accompany.

Before returning an answer, the system checks whether:

* The cited document contains the relevant information.  
* The citation supports the associated claim.  
* The document applies to the requested admission cycle.  
* Any unresolved conflict has been communicated appropriately.

This stage is important because a response can contain a valid source link while still making a claim that the source does not support.

Citation validation should therefore assess the relationship between each claim and its evidence, not merely whether a URL exists.

**Expected benefit:** Reduce misleading citations and make admission information easier to verify independently.

### **Stage 7: Abstention and Uncertainty Handling**

**Objective:** Prevent ACE from presenting uncertain information as established fact.

The system should abstain when:

* No relevant evidence is retrieved.  
* The retrieved documents do not establish the requested fact.  
* The available sources contain an unresolved contradiction.  
* The required admission cycle cannot be verified.  
* The generated claim fails evidence verification.

For example:

"I could not verify the application deadline for the requested admission cycle from the available documents. Please consult the college's official admission portal."

The system may also ask the student to clarify the college, course, or admission year if the question is ambiguous.

**Expected benefit:** Improve reliability by recognizing when the system lacks sufficient evidence to answer safely.

---

# **6\. Proposed System Architecture**

The overall proposed architecture is:

**Student Query → Query and Admission-Cycle Identification → Hybrid Retrieval → Temporal Applicability Assessment → Conflict Detection → Preliminary Answer Generation → Neural Evidence Verification → Citation Validation → Final Answer or Abstention**

The key addition is the verification pipeline between retrieval and the final response.

| Component | Responsibility |
| ----- | ----- |
| Existing RAG system | Retrieves documents and generates answers |
| Temporal metadata module | Identifies admission-cycle applicability |
| Conflict detection module | Flags contradictory admission facts |
| Neural evidence verifier | Checks whether factual claims are supported |
| Citation validator | Checks whether cited sources support the claims |
| Abstention mechanism | Prevents definitive answers when evidence is insufficient |

The existing ACE frontend, backend, student interface, and college-administrator roles can remain unchanged.

The proposed changes primarily concern how the system processes evidence and decides whether an answer is sufficiently reliable to present.

---

# **7\. What Is the Actual Research Contribution?**

This is the most important distinction to communicate to your teammates.

Your research is **not simply about building a RAG chatbot for admissions**. It investigates how temporal information handling, conflict detection, and neural evidence verification can work together to improve the reliability of admission answers.

The proposed contributions are:

**Contribution 1: Temporal admission information handling**

A method for distinguishing information applicable to the requested admission cycle from historical or temporally uncertain information.

**Contribution 2: Source-aware conflict resolution**

A method for detecting contradictions between admission documents and assessing them using source authority, verification status, and temporal applicability.

**Contribution 3: Neural evidence verification**

A claim-level verification mechanism that checks whether generated answers are supported by retrieved documents.

**Contribution 4: Reliability-oriented answer generation**

A decision process that produces evidence-grounded answers or abstains when the available evidence is insufficient.

**Contribution 5: Empirical evaluation**

A controlled comparison against conventional RAG to measure whether the proposed combination improves reliability and what computational cost it introduces.

These are proposed contributions, not established findings. Your literature review must determine whether the combination, specific algorithms, and evaluation approach are sufficiently distinct from existing research.

---

# **8\. How Will You Prove That the Proposed Method Works?**

You do not need to train a new large language model to conduct this research. You can investigate the proposed framework using existing models and a carefully prepared evaluation dataset.

### 

### 

### **Experimental setup**

Compare four configurations:

| Experiment | Configuration | Purpose |
| ----- | ----- | ----- |
| A | Conventional RAG | Establish the baseline |
| B | RAG \+ temporal filtering | Evaluate temporal handling |
| C | RAG \+ neural evidence verification | Evaluate claim verification |
| D | RAG \+ temporal filtering \+ conflict detection \+ evidence verification | Evaluate the combined framework |

For a stronger evaluation, measure conflict detection separately and include a configuration that combines temporal filtering with conflict detection but without claim verification. This will help isolate the contribution of each component.

### **Dataset**

Prepare a collection of admission questions and supporting documents covering:

* Correctly answerable questions.  
* Questions involving outdated information.  
* Questions involving conflicting admission documents.  
* Questions requiring information from multiple documents.  
* Questions for which the available evidence is insufficient.

Each example should include a reference answer or abstention label, supporting evidence, relevant admission-cycle metadata, and a label identifying the challenge being tested.

### **Evaluation metrics**

| Metric | Purpose |
| ----- | ----- |
| Answer accuracy | Measures whether answers are correct |
| Conflict detection F1 | Measures how effectively contradictions are detected |
| Evidence-support rate | Measures whether generated factual claims are supported |
| Citation accuracy | Measures whether citations support their claims |
| Abstention precision and recall | Measures whether the system handles unanswerable questions appropriately |
| Retrieval Recall@K | Measures whether relevant evidence is retrieved |
| P95 response latency | Measures the computational cost of the enhanced pipeline |

Report results for each question category as well as for the complete dataset.

The research should determine whether the proposed system improves reliability, how large the improvement is, and whether the added processing time is acceptable.

