import chromadb
import os

CHROMA_DB_ROOT = "./chroma_db"

def list_conversations():
    if not os.path.exists(CHROMA_DB_ROOT):
        print(f"Directory {CHROMA_DB_ROOT} not found.")
        return []
    
    dirs = [d for d in os.listdir(CHROMA_DB_ROOT) if d.startswith("conversation_")]
    
    # Sort by number in conversation_X
    try:
        dirs.sort(key=lambda x: int(x.split('_')[1]))
    except:
        dirs.sort()
        
    return dirs

def inspect_conversation(folder_name):
    path = os.path.join(CHROMA_DB_ROOT, folder_name)
    print(f"\n{'='*50}")
    print(f"INSPECTING: {folder_name}")
    print(f"{'='*50}")
    
    try:
        # LangChain saves to a collection named 'langchain' by default
        client = chromadb.PersistentClient(path=path)
        collections = client.list_collections()
        
        if not collections:
            print("No collections found in this database.")
            return

        for col in collections:
            print(f"Collection Name: '{col.name}'")
            # Get all data
            data = col.get()
            count = len(data['ids'])
            print(f"Total Documents: {count}")
            
            if count == 0:
                print("  (Empty collection)")
                continue

            for i in range(count):
                print(f"\n  -- Document {i+1} --")
                print(f"  ID:       {data['ids'][i]}")
                print(f"  Metadata: {data['metadatas'][i]}")
                # Truncate content for display
                content = data['documents'][i]
                preview = content[:300].replace('\n', ' ') + "..." if len(content) > 300 else content.replace('\n', ' ')
                print(f"  Content:  {preview}")
                
    except Exception as e:
        print(f"Error inspecting {folder_name}: {e}")

if __name__ == "__main__":
    conversations = list_conversations()
    
    if not conversations:
        print("No conversation databases found in ./chroma_db")
    else:
        print(f"\nFound {len(conversations)} conversation databases:")
        for idx, c in enumerate(conversations):
            print(f"{idx + 1}. {c}")
            
        print("\nOptions:")
        print("  <number> : Inspect specific conversation")
        print("  all      : Inspect all conversations")
        print("  q        : Quit")
        
        selection = input("\nYour choice: ").strip().lower()
        
        if selection == 'q':
            pass
        elif selection == 'all':
            for c in conversations:
                inspect_conversation(c)
        else:
            try:
                idx = int(selection) - 1
                if 0 <= idx < len(conversations):
                    inspect_conversation(conversations[idx])
                else:
                    print("Invalid selection number.")
            except ValueError:
                print("Invalid input.")
