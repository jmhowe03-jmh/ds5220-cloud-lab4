# %%
import boto3

#create clients for different services 
region_name='us-east-1'
ec2 = boto3.client('ec2', region_name)
s3 = boto3.client('s3', region_name)
iam = boto3.client('iam') #IAM is global


# %% [markdown]
# ### why might IAM not require a region parameter?
# 
# IAM is a global service that is available at the account level and does not need a region. Additionally as IAMs are in charge of roles and access it would not make sense for these to be specific to a region.

# %%
import logging

# Configure logging (console + local file)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("provision.log", mode="a", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)

# %%
import yaml

def load_config(path="config.yaml"):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

CONFIG = load_config("config.yaml")

# %%
def create_s3_bucket(bucket_name, region):
    """
    Create an S3 bucket in the specified region.
    
    Args:
        bucket_name (str): Name of the bucket to create
        region (str): AWS region
        
    Returns:
        str: Bucket name if successful, None otherwise
    """
    s3 = boto3.client('s3', region_name=region)
    
    try:
        # YOUR CODE HERE: Create the bucket
        # Remember: us-east-1 is a special case
        if region == 'us-east-1':
            response = s3.create_bucket(Bucket=bucket_name)
        else:
            response = s3.create_bucket(
                Bucket=bucket_name,
                CreateBucketConfiguration={'LocationConstraint': region}
            )

        logger.info(f"Successfully created bucket: {bucket_name}")
        return bucket_name
    
        # YOUR CODE HERE: Handle exceptions appropriately
        # Consider: What exceptions might occur? How should you handle them?
            #uhmm idk
    except s3.exceptions.BucketAlreadyOwnedByYou:
        logger.info(f"Bucket {bucket_name} already exists")
        return bucket_name
    except Exception as e:
        logger.error(f"Error creating bucket: {e}")
        return None

# %%
bucket_name = "vxx4kn-aws-boto3-lab"
create_s3_bucket(bucket_name, region_name)

# %% [markdown]
# ## PART4

# %%
import json

def create_iam_role(role_name):
    """
    Create an IAM role for EC2 with a trust policy.
    
    Args:
        role_name (str): Name of the IAM role
        
    Returns:
        str: Role ARN if successful, None otherwise
    """
    iam = boto3.client('iam')
    
    # Trust policy allowing EC2 to assume this role
    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"Service": "ec2.amazonaws.com"},
                "Action": "sts:AssumeRole"
            }
        ]
    }
    
    try:
        response = iam.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=json.dumps(trust_policy),
            Description='Role for EC2 to access S3'
        )
        logger.info(f"Created IAM role: {role_name}")
        return response['Role']['Arn']
    except iam.exceptions.EntityAlreadyExistsException:
        logger.warning(f"Role {role_name} already exists")
        # YOUR CODE HERE: Get and return the existing role's ARN
        # Hint: Use iam.get_role()
        iam_response = iam.get_role(RoleName=role_name)
        return iam_response['Role']['Arn']
    except Exception as e:
        logger.error(f"Error creating IAM role: {e}")
        return None

# %%
def attach_s3_policy(role_name, bucket_name):
    """
    Attach an inline policy to the role granting S3 access.
    
    Args:
        role_name (str): Name of the IAM role
        bucket_name (str): Name of the S3 bucket to grant access to
        
    Returns:
        bool: True if successful, False otherwise
    """
    iam = boto3.client('iam')
    
    policy_document = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    # YOUR CODE HERE: Add appropriate S3 actions
                    "s3:GetObject",
                    "s3:PutObject",
                    "s3:ListBucket",
                    "s3:ListAllMyBuckets"
                    
                ],
                "Resource": [
                    # YOUR CODE HERE: Add ARNs for the bucket and its objects
                    # Format: arn:aws:s3:::bucket-name and arn:aws:s3:::bucket-name/*
                    f"arn:aws:s3:::{bucket_name}",
                    f"arn:aws:s3:::{bucket_name}/*"
                ]
            }
        ]
    }
    
    try:
        # YOUR CODE HERE: Use put_role_policy to attach the inline policy
        # Policy name suggestion: 'S3AccessPolicy'
        iam.put_role_policy(
            RoleName=role_name,
            PolicyName='S3AccessPolicy',
            PolicyDocument=json.dumps(policy_document)
        )
        logger.info(f"Attached S3 policy to role {role_name}")
        return True
    
    except Exception as e:
        logger.error(f"Error attaching policy: {e}")
        return False

# %%
def create_instance_profile(profile_name, role_name):
    """
    Create an instance profile and add the IAM role to it.
    
    Args:
        profile_name (str): Name of the instance profile
        role_name (str): Name of the IAM role to add
        
    Returns:
        str: Instance profile ARN if successful, None otherwise
    """
    iam = boto3.client('iam')
    
    try:
        # YOUR CODE HERE: 
        # 1. Create the instance profile using create_instance_profile()
        # 2. Add the role to it using add_role_to_instance_profile()
        # 3. Return the ARN
        iam.create_instance_profile(InstanceProfileName=profile_name)
        iam.add_role_to_instance_profile(RoleName=role_name, InstanceProfileName=profile_name)
        profile = iam.get_instance_profile(InstanceProfileName= profile_name)
        return profile['InstanceProfile']['Arn']
        
    except iam.exceptions.EntityAlreadyExistsException:
        # YOUR CODE HERE: Handle existing profile
        # If it exists, ensure the role is added and return the ARN
        #don't create, just add role
        iam.add_role_to_instance_profile(RoleName=role_name, InstanceProfileName=profile_name)
        profile = iam.get_instance_profile(InstanceProfileName= profile_name)
        return profile['InstanceProfile']['Arn']
    
    except Exception as e:
        logger.error(f"Error creating instance profile: {e}")
        return None

# %% [markdown]
# ## PART 5

# %%
def allocate_elastic_ip():
    """
    Allocate an Elastic IP address.
    
    Returns:
        dict: Dictionary with 'AllocationId' and 'PublicIp', or None
    """
    ec2 = boto3.client('ec2', region_name=CONFIG['region'])
    
    try:
        # YOUR CODE HERE: Allocate an EIP for VPC
        # Hint: Use allocate_address with Domain='vpc'
        response = ec2.allocate_address(Domain='vpc')
        
        return {'AllocationId': response['AllocationId'],
            'PublicIp': response['PublicIp'] }
    except Exception as e:
        logger.error(f"Error allocating Elastic IP: {e}")
        return None

# %%
def associate_elastic_ip(instance_id, allocation_id):
    """
    Associate an Elastic IP with an EC2 instance.
    
    Args:
        instance_id (str): ID of the EC2 instance
        allocation_id (str): Allocation ID of the Elastic IP
        
    Returns:
        str: Association ID if successful, None otherwise
    """
    ec2 = boto3.client('ec2', region_name=CONFIG['region'])
    
    try:
        # YOUR CODE HERE: Associate the EIP with the instance
        response = ec2.associate_address(
            InstanceId=instance_id,
            AllocationId=allocation_id
        )
        return response['AssociationId']
    except Exception as e:
        logger.error(f"Error associating Elastic IP: {e}")
        return None

# %% [markdown]
# ## part 6
# 

# %%
def launch_ec2_instance(instance_type, ami_id, key_name, security_group, instance_profile_name, bucket_name):
    """
    Launch an EC2 instance with user data and instance profile.
    
    Args:
        instance_type (str): EC2 instance type
        ami_id (str): AMI ID to use
        key_name (str): SSH key pair name
        security_group (str): Security Group ID
        instance_profile_name (str): Instance profile name
        bucket_name (str): S3 bucket name
        
    Returns:
        str: Instance ID if successful, None otherwise
    """
    ec2 = boto3.client('ec2', region_name=CONFIG['region'])
    
    # User data script - bootstraps the instance
    user_data_script = f"""#!/bin/bash
    apt update
    apt upgrade -y

    snap install docker
    sleep 10
    docker run -d --restart=always -p 8888:8888 quay.io/jupyter/base-notebook start-notebook.py --NotebookApp.token='my-token'
    
    # Test S3 access by copying a file
    aws s3 cp /var/log/apt/history.log s3://{bucket_name}/
    """
    
    try:
        response = ec2.run_instances(
            ImageId=ami_id,
            InstanceType=instance_type,
            KeyName=key_name,
            MinCount=1,
            MaxCount=1,
            UserData=user_data_script,
            SecurityGroupIds=[security_group],
            IamInstanceProfile={'Name': instance_profile_name},
            TagSpecifications=[
                {
                    'ResourceType': 'instance',
                    'Tags': [
                        {'Key': 'Name', 'Value': 'boto3-lab-instance'},
                        {'Key': 'Lab', 'Value': 'IaC-Python'}
                    ]
                }
            ]
        )
        
        instance_id = response['Instances'][0]['InstanceId']
        logger.info(f"Launched instance: {instance_id}")
        
        # YOUR CODE HERE: Wait for instance to be running
        # Hint: Use waiter = ec2.get_waiter('instance_running')
        #       then waiter.wait(InstanceIds=[instance_id])
        waiter = ec2.get_waiter('instance_running')
        waiter.wait(InstanceIds=[instance_id])
        
        return instance_id
        
    except Exception as e:
        logger.error(f"Error launching instance: {e}")
        return None


# %% [markdown]
# ## PART 7

# %%
def main():
    """
    Main function to provision complete infrastructure.
    """
    logger.info("Starting infrastructure provisioning...")
    
    # Step 1: Create S3 bucket
    # YOUR CODE HERE
    bucket_name = CONFIG['bucket_name']
    create_s3_bucket(bucket_name, CONFIG['region'])
    
    # Step 2: Create IAM role
    # YOUR CODE HERE
    role_name = CONFIG['instance']['role_name']
    create_iam_role(role_name)
    
    # Step 3: Attach S3 policy to role
    # YOUR CODE HERE
    attach_s3_policy(role_name, bucket_name)
    
    # Step 4: Create instance profile
    # YOUR CODE HERE
    instance_profile_name = CONFIG["instance"]["instance_profile_name"]
    create_instance_profile(instance_profile_name, role_name)
    
    # Note: IAM resources need time to propagate
    logger.info("Waiting 10 seconds for IAM resources to propagate...")
    import time
    time.sleep(10)
    
    # Step 5: Launch EC2 instance
    # YOUR CODE HERE
    instance_id = launch_ec2_instance(
        CONFIG['instance']['instance_type'],
        CONFIG['instance']['ami_id'],
        CONFIG['instance']['key_name'],
        CONFIG['instance']['security_group_id'],
        instance_profile_name,
        bucket_name
    )
    
    # Step 6: Allocate Elastic IP
    # YOUR CODE HERE
    elastic_ip_info = allocate_elastic_ip()
    
    # Step 7: Associate Elastic IP with instance
    # YOUR CODE HERE
    associate_elastic_ip(instance_id, elastic_ip_info['AllocationId'])
    
    logger.info("Infrastructure provisioning complete!")
    logger.info(f"Your instance is accessible at: {elastic_ip_info['PublicIp']}")
    logger.info(f"S3 bucket created: {CONFIG['bucket_name']}")
    
    return {
        'instance_id': instance_id,
        'public_ip': elastic_ip_info['PublicIp'],
        'bucket_name': CONFIG['bucket_name']
    }


if __name__ == "__main__":
    main()

# %%
def cleanup(bucket_name, role_name, instance_profile_name):
    """
    Cleanup all created resources.
    """
#cleanupo s3 bucket
    s3 = boto3.client('s3')
    try:
        s3.delete_bucket(Bucket=bucket_name)
        logger.info(f"Deleted S3 bucket: {bucket_name}")
    except Exception as e:
        logger.error(f"Error deleting bucket {bucket_name}: {e}")

# Cleanup IAM resources
    iam = boto3.client('iam')
#profile
    try:
        iam.delete_instance_profile(InstanceProfileName=instance_profile_name)
        logger.info(f"Deleted instance profile: {instance_profile_name}")
    except Exception as e:
        logger.error(f"Error deleting instance profile {instance_profile_name}: {e}")

#policy
    try:
        iam.delete_role_policy(
            RoleName=role_name,
            PolicyName='S3AccessPolicy'
        )
        logger.info(f"Deleted inline policy from role {role_name}")
    except Exception as e:
        logger.error(f"Error deleting inline policy from role {role_name}: {e}")
    
#role
    try:
        iam.remove_role_from_instance_profile(
            RoleName=role_name,
            InstanceProfileName=instance_profile_name
        )
        logger.info(f"Removed role {role_name} from instance profile {instance_profile_name}")
    except Exception as e:
        logger.error(f"Error removing role from instance profile: {e}")

#iam role
    try:
        iam.delete_role(RoleName=role_name)
        logger.info(f"Deleted IAM role: {role_name}")
    except Exception as e:
        logger.error(f"Error deleting IAM role {role_name}: {e}")

#ec2
    ec2 = boto3.client('ec2', region_name=CONFIG['region'])
    try:
        # Describe instances with the specific tag
        response = ec2.describe_instances(
            Filters=[
                {
                    'Name': 'tag:Lab',
                    'Values': CONFIG['instance']['ami_id']
                }
            ]
        )
        
        instance_ids = []
        for reservation in response['Reservations']:
            for instance in reservation['Instances']:
                instance_ids.append(instance['InstanceId'])
        
        if instance_ids: #apparently it always expects a list, even if it's just one instance :/
            ec2.terminate_instances(InstanceIds=instance_ids)
            logger.info(f"Terminated instances: {instance_ids}")
        else:
            logger.info("No instances found to terminate.")
    except Exception as e:
        logger.error(f"Error terminating instances: {e}")

#elastic ip
    try:
        elastic_ip_info = allocate_elastic_ip()
        if elastic_ip_info:
            ec2.release_address(AllocationId=elastic_ip_info['AllocationId'])
            logger.info(f"Released Elastic IP: {elastic_ip_info['PublicIp']}")
        else:
            logger.info("No Elastic IPs found to release.")
    except Exception as e:
        logger.error(f"Error releasing Elastic IP: {e}")        




#role_name = CONFIG['instance']['role_name']
#instance_profile_name = CONFIG["instance"]["instance_profile_name"]
#cleanup(bucket_name, role_name, instance_profile_name)

# %% [markdown]
# ## PART 7
# Reflection Questions
#What are the advantages of using boto3 for infrastructure provisioning compared to the AWS Console or CLI?
    # Easier to scale if you are creating multiple instances or resources that will be reapeated often.
#How does IAM role propagation affect automation workflows? How might you handle this in production?
    # IAMs take a few seconds to propogate. Because of this it is import to build in wait periods during production.
#What security considerations should you keep in mind when writing infrastructure code?
    # Never add keys or sensitive infromation directly to the infrastucture code. Use environments variables and loops to make processes easier. Be aware of who has permissions to what ports are open.
#How would you extend this code to be reusable across multiple environments (dev, staging, prod)?
    # I would make the instance type bigger to handle increased usage. I would add more security groups and would probably need to add more instances/yaml files if I need multiple environments. 
#Why must Elastic IP association happen so late in the logical flow?
    #You cannot get an elastic IP address until after the instance is created.
