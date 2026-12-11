# GeoQuiz Distributed

<img src="web/images/screenshot.png" alt="GeoQuiz screenshot" width="75%">

A geography quiz game inspired by the Brazilian TV show _Show do Milhão_, built as a distributed system in Python.

Answer 10 multiple-choice questions, from easy to final, and use three lifelines along the way: **50/50**, **skip** and **free pass**. Faster answers earn bonus points, and one wrong answer ends the game.

## How it works

Behind the game there is a small distributed system:

- a **client** that only talks to the load balancer
- a **load balancer** built from scratch, using Round-Robin and skipping servers that are down
- **3 stateless Flask servers**, so any server can answer any request
- a shared **SQLite** database

## How to run

Requires **Python 3.12+**.

Install the dependencies (only the first time):

```bash
python -m pip install -r requirements.txt
```

Start the system:

```bash
python iniciar_servicos.py
```

The game opens in your browser at `http://localhost:8000`.

To play in the terminal instead, run in another terminal:

```bash
python -m cliente.cliente
```

## About this Project

This quiz was developed as part of an assignment for the Distributed Systems course at the State University of Maringá (UEM), under the supervision of Prof. Dr. Alisson R. Svaigen.
