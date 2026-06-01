import multiprocessing as mp
import time
import sys
import os
import yaml

# Ensure src modules can be imported
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.core.hand_tracker import run_tracker
from src.ml.classifier import run_ml_pipeline
from src.interaction.dispatcher import ActionDispatcher
from src.interaction.state_machine import GestureStateMachine
from src.ui.overlay import run_hud

def load_config():
    config_path = os.path.join(os.path.dirname(__file__), "config", "gesture_config.yaml")
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    return {}

def dispatcher_loop(state_queue, hud_queue, config):
    print("[Dispatcher] Started.")
    
    state_machine = GestureStateMachine(config)
    dispatcher = ActionDispatcher(config)
    
    while True:
        try:
            state_dict = state_queue.get()
            if state_dict is None:
                continue
                
            mode = dispatcher.context.get_active_mode()
            state_dict['mode'] = mode
            
            # Step 1: Run FSM
            fsm_state, action = state_machine.process(state_dict)
            state_dict['fsm_state'] = fsm_state.name
            state_dict['dispatched_action'] = action
            
            # Step 2: Run Dispatcher
            dispatcher.process_fsm_output(fsm_state, action, state_dict)
            
            # Step 3: Update HUD
            if hud_queue.full():
                try:
                    hud_queue.get_nowait()
                except Exception:
                    pass
            hud_queue.put(state_dict)
            
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[Dispatcher] Error: {e}")

if __name__ == '__main__':
    mp.freeze_support()
    print("Initializing Intelligent Spatial Interaction Framework (ISIF)...")
    
    config = load_config()
    
    # Inter-process queues
    landmark_queue = mp.Queue(maxsize=2)
    state_queue = mp.Queue(maxsize=2)
    hud_queue = mp.Queue(maxsize=2)
    
    # Define processes
    p_tracker = mp.Process(target=run_tracker, args=(landmark_queue, False))
    p_ml = mp.Process(target=run_ml_pipeline, args=(landmark_queue, state_queue, config))
    p_dispatcher = mp.Process(target=dispatcher_loop, args=(state_queue, hud_queue, config))
    p_hud = mp.Process(target=run_hud, args=(hud_queue,))
    
    # Start processes
    processes = [p_tracker, p_ml, p_dispatcher, p_hud]
    for p in processes:
        p.start()
        
    print("System fully initialized. Press Ctrl+C to stop.")
    
    try:
        while True:
            time.sleep(1)
            # If any process dies, shutdown system
            if not all(p.is_alive() for p in processes):
                print("A core process terminated unexpectedly.")
                break
    except KeyboardInterrupt:
        print("Shutting down...")
        
    for p in processes:
        if p.is_alive():
            p.terminate()
        p.join()
        
    print("System Shutdown Complete.")
