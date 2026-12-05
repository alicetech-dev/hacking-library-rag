
import click
import asyncio
from getpass import getpass

from database import get_user_by_email, get_session
from auth import verify_password
from orchestrator import search_qdrant, get_ai_completion

@click.group()
def cli():
    """A CLI for interacting with the Qdrant database."""
    pass

@cli.command()
@click.option('--email', prompt=True, help='Your email address.')
def login(email):
    """Authenticates the user and provides a token."""
    password = getpass('Password: ')
    
    session = next(get_session())
    try:
        user = get_user_by_email(email, session)
        if user and verify_password(password, user.hashed_password):
            click.echo("Login successful!")
            # In a real CLI, you'd save a token. For now, we'll proceed directly.
            
            while True:
                query = click.prompt("Enter your query (or 'exit' to quit")
                if query.lower() == 'exit':
                    break
                
                # Perform the search and get completion
                # Note: This is a simplified async call.
                # In a real-world scenario, you might run the whole CLI with asyncio.
                asyncio.run(run_query(query, user.id))

        else:
            click.echo("Invalid email or password.")
    finally:
        session.close()

async def run_query(query: str, user_id: int):
    """
    Asynchronously runs the search and completion.
    """
    click.echo("Searching for relevant documents...")
    search_results = search_qdrant(query, user_id)
    
    if not search_results:
        click.echo("No relevant documents found.")
        return

    context = "\n".join([result['text'] for result in search_results])
    prompt = f"Context:\n{context}\n\nQuestion: {query}\n\nAnswer:"
    
    click.echo("Getting AI completion...")
    answer = await get_ai_completion(prompt)
    
    click.echo("\n--- AI Answer ---")
    click.echo(answer)
    click.echo("--------------------\n")


if __name__ == '__main__':
    cli()
