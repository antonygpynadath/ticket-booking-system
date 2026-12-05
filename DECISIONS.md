## Points to Note:

No authentication is required, thus all API endpoints are open to all

## Database decisions

- all theatres has a single screen,
  - thus we have not created a table to keep theatre - screen mapping
  - all theatre layout will be mapped directly to the theatre id, instead of screen id
  - the layout of all screen is seeded to database, the UI does not support layout changes or layout creation
  - endpoints or UI to modify, create and delete layouts is not required in this assignment
  - payment is not considered in the assignment, so all records related to seat type and rate are not kept anywhere

## GAPS identified in assignment document

- provision to create new theatres is not mention:
  - current assumption is, theatre details only need to be seeded to database
  - admin will not have provision to create theatres, since they would not be able to create layouts for them
