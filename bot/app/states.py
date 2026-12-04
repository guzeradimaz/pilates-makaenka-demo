from aiogram.fsm.state import State, StatesGroup


class Trial(StatesGroup):
    exp = State()
    note = State()
    goal = State()
    pick = State()
